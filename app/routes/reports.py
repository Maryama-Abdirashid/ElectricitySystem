from datetime import date, timedelta

from flask import Blueprint, abort, render_template, request, send_file
from flask_login import current_user

from app.extensions import db
from app.models import CUSTOMER_CATEGORIES, Customer, PaymentMethod, SystemSetting
from app.services.pdf_service import generate_report_pdf
from app.services.report_service import (
    get_annual_revenue_report,
    get_customer_billing_history_report,
    get_daily_revenue_report,
    get_electricity_consumption_report,
    get_monthly_revenue_report,
    get_payment_transactions_report,
    get_unpaid_bills_report,
)
from app.services.security import role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")

REPORT_TYPES = {
    "daily_revenue": "Daily Revenue Report",
    "monthly_revenue": "Monthly Revenue Report",
    "annual_revenue": "Annual Revenue Report",
    "customer_billing": "Customer Billing History",
    "unpaid_bills": "Unpaid & Outstanding Bills",
    "consumption": "Electricity Consumption Report",
    "payment_transactions": "Payment Transactions Report",
}

STAFF_ALLOWED_REPORTS = {
    "customer_billing",
    "unpaid_bills",
    "consumption",
    "payment_transactions",
}


def _parse_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _build_report_context(report_type: str):
    if report_type not in REPORT_TYPES:
        abort(404)
    if current_user.is_staff and report_type not in STAFF_ALLOWED_REPORTS:
        abort(403)

    today = date.today()
    start_date = _parse_date(request.args.get("start_date"))
    end_date = _parse_date(request.args.get("end_date"))
    year = request.args.get("year", type=int) or today.year
    month = request.args.get("month", type=int)
    customer_id = request.args.get("customer_id", type=int)
    status_filter = (request.args.get("status") or "").strip().lower()
    category = (request.args.get("category") or "").strip().lower()
    method_id = request.args.get("method_id", type=int)

    if report_type == "daily_revenue":
        data = get_daily_revenue_report(start_date or (today - timedelta(days=30)), end_date or today)
    elif report_type == "monthly_revenue":
        data = get_monthly_revenue_report(year)
    elif report_type == "annual_revenue":
        data = get_annual_revenue_report()
    elif report_type == "customer_billing":
        data = get_customer_billing_history_report(customer_id, start_date, end_date)
    elif report_type == "unpaid_bills":
        data = get_unpaid_bills_report(status_filter)
    elif report_type == "consumption":
        data = get_electricity_consumption_report(
            request.args.get("year", type=int), month, category or None
        )
    else:
        data = get_payment_transactions_report(start_date, end_date, method_id)

    return {
        "report_type": report_type,
        "report_title": REPORT_TYPES[report_type],
        "data": data,
        "filters": {
            "start_date": (start_date or (today - timedelta(days=30))).isoformat() if report_type == "daily_revenue" else (start_date.isoformat() if start_date else ""),
            "end_date": (end_date or today).isoformat() if report_type == "daily_revenue" else (end_date.isoformat() if end_date else ""),
            "year": year,
            "month": month,
            "customer_id": customer_id,
            "status": status_filter,
            "category": category,
            "method_id": method_id,
        },
    }


@reports_bp.route("/")
@role_required("admin", "staff")
def index():
    default_type = "daily_revenue" if current_user.is_admin else "customer_billing"
    report_type = request.args.get("type", default_type)
    ctx = _build_report_context(report_type)

    customers = db.session.query(Customer).order_by(Customer.full_name).all()
    methods = db.session.query(PaymentMethod).order_by(PaymentMethod.name).all()
    available_reports = (
        REPORT_TYPES
        if current_user.is_admin
        else {k: v for k, v in REPORT_TYPES.items() if k in STAFF_ALLOWED_REPORTS}
    )

    return render_template(
        "reports/index.html",
        **ctx,
        available_reports=available_reports,
        customers=customers,
        methods=methods,
        categories=CUSTOMER_CATEGORIES,
    )


@reports_bp.route("/export/<report_type>/pdf")
@role_required("admin", "staff")
def export_pdf(report_type: str):
    ctx = _build_report_context(report_type)
    currency = SystemSetting.get_value("currency_symbol", "$")
    data = ctx["data"]
    title = ctx["report_title"]
    subtitle = f"Generated on {date.today().isoformat()}"
    summary_items = []

    if report_type == "daily_revenue":
        subtitle = f"Period: {data['start_date']} to {data['end_date']}"
        columns = ["Date", "Transactions", f"Total Collected ({currency})"]
        rows = [
            [str(r.day), str(r.tx_count), f"{currency}{float(r.total_amount):,.2f}"]
            for r in data["rows"]
        ]
        summary_items = [
            ("Total Transactions", str(data["total_transactions"])),
            ("Total Revenue", f"{currency}{data['total_revenue']:,.2f}"),
        ]
    elif report_type == "monthly_revenue":
        subtitle = f"Year: {data['year']}"
        columns = ["Month", "Bills", f"Billed ({currency})", "Payments", f"Collected ({currency})"]
        rows = [
            [
                r["month_name"],
                str(r["bill_count"]),
                f"{currency}{r['billed']:,.2f}",
                str(r["tx_count"]),
                f"{currency}{r['collected']:,.2f}",
            ]
            for r in data["rows"]
        ]
        summary_items = [
            ("Total Billed", f"{currency}{data['total_billed']:,.2f}"),
            ("Total Collected", f"{currency}{data['total_collected']:,.2f}"),
        ]
    elif report_type == "annual_revenue":
        columns = ["Year", "Bills", "Units (kWh)", f"Billed ({currency})", "Payments", f"Collected ({currency})"]
        rows = [
            [
                str(r["year"]),
                str(r["bill_count"]),
                f"{r['units_consumed']:,.2f}",
                f"{currency}{r['billed']:,.2f}",
                str(r["tx_count"]),
                f"{currency}{r['collected']:,.2f}",
            ]
            for r in data["rows"]
        ]
        summary_items = [
            ("Total Billed", f"{currency}{data['total_billed']:,.2f}"),
            ("Total Collected", f"{currency}{data['total_collected']:,.2f}"),
        ]
    elif report_type == "customer_billing":
        columns = ["Invoice #", "Customer", "Meter #", "Period", "Units (kWh)", f"Total ({currency})", f"Paid ({currency})", f"Balance ({currency})", "Status"]
        rows = [
            [
                b.invoice_number,
                b.customer.full_name,
                b.meter.meter_number,
                b.period_label,
                f"{b.units_consumed:,.2f}",
                f"{currency}{b.total_amount:,.2f}",
                f"{currency}{b.amount_paid:,.2f}",
                f"{currency}{b.balance_due:,.2f}",
                b.status.upper(),
            ]
            for b in data["bills"]
        ]
        summary_items = [
            ("Total Billed", f"{currency}{data['total_billed']:,.2f}"),
            ("Total Paid", f"{currency}{data['total_paid']:,.2f}"),
            ("Total Balance", f"{currency}{data['total_balance']:,.2f}"),
        ]
    elif report_type == "unpaid_bills":
        columns = ["Invoice #", "Customer", "Phone", "Period", "Due Date", f"Total ({currency})", f"Balance ({currency})", "Status"]
        rows = [
            [
                b.invoice_number,
                b.customer.full_name,
                b.customer.phone,
                b.period_label,
                b.due_date.strftime("%Y-%m-%d"),
                f"{currency}{b.total_amount:,.2f}",
                f"{currency}{b.balance_due:,.2f}",
                b.status.upper(),
            ]
            for b in data["bills"]
        ]
        summary_items = [
            ("Open Invoices", str(len(data["bills"]))),
            ("Total Outstanding", f"{currency}{data['total_outstanding']:,.2f}"),
        ]
    elif report_type == "consumption":
        columns = ["Period", "Customer", "Category", "Meter #", "Prev", "Curr", "Units (kWh)", "Reading Date"]
        rows = [
            [
                r.period_label,
                r.customer.full_name,
                r.customer.customer_category.title(),
                r.meter.meter_number,
                f"{r.previous_reading:,.2f}",
                f"{r.current_reading:,.2f}",
                f"{r.units_consumed:,.2f}",
                r.reading_date.strftime("%Y-%m-%d"),
            ]
            for r in data["readings"]
        ]
        summary_items = [
            ("Total Readings", str(len(data["readings"]))),
            ("Total Consumption", f"{data['total_units']:,.2f} kWh"),
        ]
    else:
        columns = ["Receipt #", "Date", "Customer", "Invoice #", "Method", "Ref", f"Amount ({currency})"]
        rows = [
            [
                p.receipt_number,
                p.payment_date.strftime("%Y-%m-%d %H:%M"),
                p.customer.full_name,
                p.bill.invoice_number,
                p.payment_method.name,
                p.transaction_reference or "-",
                f"{currency}{p.amount:,.2f}",
            ]
            for p in data["payments"]
        ]
        summary_items = [
            ("Transactions", str(len(data["payments"]))),
            ("Total Collected", f"{currency}{data['total_amount']:,.2f}"),
        ]

    pdf_buf = generate_report_pdf(title, subtitle, columns, rows, summary_items)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{report_type}_{date.today().isoformat()}.pdf",
    )
