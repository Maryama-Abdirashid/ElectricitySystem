from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Bill, Customer, Meter, MeterReading
from app.services.billing_service import (
    generate_bill_from_reading,
    generate_bills_for_period,
    sync_overdue_statuses,
)
from app.services.exceptions import DomainError
from app.services.pdf_service import generate_invoice_pdf
from app.services.security import ensure_customer_access, role_required

bills_bp = Blueprint("bills", __name__, url_prefix="/bills")


@bills_bp.route("/")
@login_required
def list_bills():
    sync_overdue_statuses()
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip().lower()
    year = request.args.get("year", type=int)
    month = request.args.get("month", type=int)
    page = request.args.get("page", 1, type=int)

    query = db.session.query(Bill).join(Customer).join(Meter)

    if current_user.is_customer:
        if not current_user.customer_profile:
            return render_template("bills/list.html", bills=[], pagination=None, q=q, status=status, year=year, month=month, unbilled_count=0, today=date.today())
        query = query.filter(Bill.customer_id == current_user.customer_profile.id)
    elif q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                Bill.invoice_number.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.customer_number.ilike(pattern),
                Meter.meter_number.ilike(pattern),
            )
        )

    if status in ("unpaid", "partial", "paid", "overdue"):
        query = query.filter(Bill.status == status)
    if year:
        query = query.filter(Bill.billing_year == year)
    if month:
        query = query.filter(Bill.billing_month == month)

    pagination = query.order_by(
        Bill.billing_year.desc(), Bill.billing_month.desc(), Bill.id.desc()
    ).paginate(page=page, per_page=15, error_out=False)

    unbilled_count = 0
    if current_user.has_role("admin", "staff"):
        unbilled_count = (
            db.session.query(MeterReading)
            .outerjoin(Bill, Bill.reading_id == MeterReading.id)
            .filter(Bill.id.is_(None))
            .count()
        )

    return render_template(
        "bills/list.html",
        bills=pagination.items,
        pagination=pagination,
        q=q,
        status=status,
        year=year,
        month=month,
        unbilled_count=unbilled_count,
        today=date.today(),
    )


@bills_bp.route("/generate-from-reading/<int:reading_id>", methods=["POST"])
@role_required("admin", "staff")
def generate_from_reading(reading_id: int):
    try:
        bill = generate_bill_from_reading(reading_id, generated_by=current_user.id)
        flash(f"Invoice {bill.invoice_number} generated successfully.", "success")
        return redirect(url_for("bills.detail_bill", bill_id=bill.id))
    except DomainError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("readings.list_readings"))


@bills_bp.route("/generate-period", methods=["POST"])
@role_required("admin", "staff")
def generate_period():
    year = request.form.get("billing_year", type=int) or date.today().year
    month = request.form.get("billing_month", type=int) or date.today().month
    try:
        created = generate_bills_for_period(year, month, generated_by=current_user.id)
        if created:
            flash(f"Generated {len(created)} monthly bill(s) for {year:04d}-{month:02d}.", "success")
        else:
            flash(f"No unbilled meter readings found for {year:04d}-{month:02d}.", "info")
    except DomainError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("bills.list_bills"))


@bills_bp.route("/<int:bill_id>")
@login_required
def detail_bill(bill_id: int):
    bill = db.session.get(Bill, bill_id)
    if not bill:
        flash("Invoice not found.", "warning")
        return redirect(url_for("bills.list_bills"))
    ensure_customer_access(bill.customer_id)
    return render_template("bills/detail.html", bill=bill)


@bills_bp.route("/<int:bill_id>/pdf")
@login_required
def download_bill_pdf(bill_id: int):
    bill = db.session.get(Bill, bill_id)
    if not bill:
        flash("Invoice not found.", "warning")
        return redirect(url_for("bills.list_bills"))
    ensure_customer_access(bill.customer_id)
    pdf_buf = generate_invoice_pdf(bill)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{bill.invoice_number}.pdf",
    )
