import calendar
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import extract, func

from app.extensions import db
from app.models import Bill, Customer, Meter, MeterReading, Payment, PaymentMethod


def get_admin_staff_dashboard_data(year: Optional[int] = None) -> dict:
    """Aggregate real-time PostgreSQL metrics for Admin and Staff dashboards."""
    target_year = year or date.today().year

    total_customers = db.session.query(func.count(Customer.id)).scalar() or 0
    active_customers = (
        db.session.query(func.count(Customer.id)).filter(Customer.is_active.is_(True)).scalar() or 0
    )
    total_bills = db.session.query(func.count(Bill.id)).scalar() or 0
    total_revenue = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).scalar() or Decimal("0.00")

    unpaid_bills_count = (
        db.session.query(func.count(Bill.id))
        .filter(Bill.status.in_(["unpaid", "partial", "overdue"]))
        .scalar()
        or 0
    )
    outstanding_amount = (
        db.session.query(func.coalesce(func.sum(Bill.balance_due), 0))
        .filter(Bill.balance_due > 0)
        .scalar()
        or Decimal("0.00")
    )
    paid_bills_count = (
        db.session.query(func.count(Bill.id)).filter(Bill.status == "paid").scalar() or 0
    )
    total_units_consumed = (
        db.session.query(func.coalesce(func.sum(MeterReading.units_consumed), 0)).scalar()
        or Decimal("0.00")
    )

    # Monthly revenue for selected year (payments grouped by month)
    monthly_rev_rows = (
        db.session.query(
            extract("month", Payment.payment_date).label("month"),
            func.coalesce(func.sum(Payment.amount), 0).label("revenue"),
        )
        .filter(extract("year", Payment.payment_date) == target_year)
        .group_by(extract("month", Payment.payment_date))
        .all()
    )
    rev_map = {int(r.month): float(r.revenue) for r in monthly_rev_rows}

    monthly_billed_rows = (
        db.session.query(
            Bill.billing_month.label("month"),
            func.coalesce(func.sum(Bill.total_amount), 0).label("billed"),
        )
        .filter(Bill.billing_year == target_year)
        .group_by(Bill.billing_month)
        .all()
    )
    billed_map = {int(r.month): float(r.billed) for r in monthly_billed_rows}

    months = [calendar.month_abbr[m] for m in range(1, 13)]
    monthly_revenue = [rev_map.get(m, 0.0) for m in range(1, 13)]
    monthly_billed = [billed_map.get(m, 0.0) for m in range(1, 13)]

    # Bill status breakdown
    status_rows = (
        db.session.query(Bill.status, func.count(Bill.id))
        .group_by(Bill.status)
        .all()
    )
    status_counts = {status: int(cnt) for status, cnt in status_rows}

    recent_transactions = (
        db.session.query(Payment)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(8)
        .all()
    )
    recent_bills = (
        db.session.query(Bill)
        .order_by(Bill.billing_date.desc(), Bill.id.desc())
        .limit(6)
        .all()
    )

    return {
        "target_year": target_year,
        "total_customers": int(total_customers),
        "active_customers": int(active_customers),
        "total_bills": int(total_bills),
        "total_revenue": Decimal(total_revenue).quantize(Decimal("0.01")),
        "unpaid_bills_count": int(unpaid_bills_count),
        "outstanding_amount": Decimal(outstanding_amount).quantize(Decimal("0.01")),
        "paid_bills_count": int(paid_bills_count),
        "total_units_consumed": Decimal(total_units_consumed).quantize(Decimal("0.01")),
        "chart_months": months,
        "chart_monthly_revenue": monthly_revenue,
        "chart_monthly_billed": monthly_billed,
        "status_counts": {
            "paid": status_counts.get("paid", 0),
            "partial": status_counts.get("partial", 0),
            "unpaid": status_counts.get("unpaid", 0),
            "overdue": status_counts.get("overdue", 0),
        },
        "recent_transactions": recent_transactions,
        "recent_bills": recent_bills,
    }


def get_customer_dashboard_data(customer_id: int) -> dict:
    """Aggregate dashboard metrics and consumption history for a single customer."""
    customer = db.session.get(Customer, customer_id)
    total_bills = (
        db.session.query(func.count(Bill.id)).filter_by(customer_id=customer_id).scalar() or 0
    )
    paid_bills_count = (
        db.session.query(func.count(Bill.id))
        .filter_by(customer_id=customer_id, status="paid")
        .scalar()
        or 0
    )
    unpaid_bills_count = (
        db.session.query(func.count(Bill.id))
        .filter(
            Bill.customer_id == customer_id,
            Bill.status.in_(["unpaid", "partial", "overdue"]),
        )
        .scalar()
        or 0
    )
    outstanding_balance = (
        db.session.query(func.coalesce(func.sum(Bill.balance_due), 0))
        .filter(Bill.customer_id == customer_id, Bill.balance_due > 0)
        .scalar()
        or Decimal("0.00")
    )
    total_paid = (
        db.session.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.customer_id == customer_id)
        .scalar()
        or Decimal("0.00")
    )
    total_units = (
        db.session.query(func.coalesce(func.sum(MeterReading.units_consumed), 0))
        .filter(MeterReading.customer_id == customer_id)
        .scalar()
        or Decimal("0.00")
    )

    readings = (
        db.session.query(MeterReading)
        .filter_by(customer_id=customer_id)
        .order_by(MeterReading.billing_year.desc(), MeterReading.billing_month.desc())
        .limit(12)
        .all()
    )
    readings_asc = list(reversed(readings))

    chart_labels = [r.period_label for r in readings_asc]
    chart_units = [float(r.units_consumed) for r in readings_asc]

    recent_bills = (
        db.session.query(Bill)
        .filter_by(customer_id=customer_id)
        .order_by(Bill.billing_year.desc(), Bill.billing_month.desc(), Bill.id.desc())
        .limit(6)
        .all()
    )
    recent_payments = (
        db.session.query(Payment)
        .filter_by(customer_id=customer_id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(6)
        .all()
    )

    return {
        "customer": customer,
        "total_bills": int(total_bills),
        "paid_bills_count": int(paid_bills_count),
        "unpaid_bills_count": int(unpaid_bills_count),
        "outstanding_balance": Decimal(outstanding_balance).quantize(Decimal("0.01")),
        "total_paid": Decimal(total_paid).quantize(Decimal("0.01")),
        "total_units": Decimal(total_units).quantize(Decimal("0.01")),
        "chart_labels": chart_labels,
        "chart_units": chart_units,
        "recent_bills": recent_bills,
        "recent_payments": recent_payments,
    }


def get_daily_revenue_report(start_date: Optional[date] = None, end_date: Optional[date] = None) -> dict:
    end = end_date or date.today()
    start = start_date or (end - timedelta(days=30))

    day_expr = func.date(Payment.payment_date)
    rows = (
        db.session.query(
            day_expr.label("day"),
            func.count(Payment.id).label("tx_count"),
            func.coalesce(func.sum(Payment.amount), 0).label("total_amount"),
        )
        .filter(day_expr >= start, day_expr <= end)
        .group_by(day_expr)
        .order_by(day_expr.desc())
        .all()
    )
    total_revenue = sum((Decimal(r.total_amount) for r in rows), Decimal("0.00"))
    total_tx = sum(int(r.tx_count) for r in rows)
    return {
        "start_date": start,
        "end_date": end,
        "rows": rows,
        "total_revenue": total_revenue.quantize(Decimal("0.01")),
        "total_transactions": total_tx,
    }


def get_monthly_revenue_report(year: Optional[int] = None) -> dict:
    target_year = year or date.today().year
    rev_rows = (
        db.session.query(
            extract("month", Payment.payment_date).label("month"),
            func.count(Payment.id).label("tx_count"),
            func.coalesce(func.sum(Payment.amount), 0).label("collected"),
        )
        .filter(extract("year", Payment.payment_date) == target_year)
        .group_by(extract("month", Payment.payment_date))
        .all()
    )
    rev_map = {int(r.month): (int(r.tx_count), Decimal(r.collected)) for r in rev_rows}

    bill_rows = (
        db.session.query(
            Bill.billing_month.label("month"),
            func.count(Bill.id).label("bill_count"),
            func.coalesce(func.sum(Bill.total_amount), 0).label("billed"),
        )
        .filter(Bill.billing_year == target_year)
        .group_by(Bill.billing_month)
        .all()
    )
    bill_map = {int(r.month): (int(r.bill_count), Decimal(r.billed)) for r in bill_rows}

    records = []
    total_billed = Decimal("0.00")
    total_collected = Decimal("0.00")
    for m in range(1, 13):
        b_count, billed = bill_map.get(m, (0, Decimal("0.00")))
        tx_count, collected = rev_map.get(m, (0, Decimal("0.00")))
        total_billed += billed
        total_collected += collected
        records.append({
            "month_num": m,
            "month_name": calendar.month_name[m],
            "bill_count": b_count,
            "billed": billed.quantize(Decimal("0.01")),
            "tx_count": tx_count,
            "collected": collected.quantize(Decimal("0.01")),
        })

    return {
        "year": target_year,
        "rows": records,
        "total_billed": total_billed.quantize(Decimal("0.01")),
        "total_collected": total_collected.quantize(Decimal("0.01")),
    }


def get_annual_revenue_report() -> dict:
    rev_rows = (
        db.session.query(
            extract("year", Payment.payment_date).label("year"),
            func.count(Payment.id).label("tx_count"),
            func.coalesce(func.sum(Payment.amount), 0).label("collected"),
        )
        .group_by(extract("year", Payment.payment_date))
        .all()
    )
    rev_map = {int(r.year): (int(r.tx_count), Decimal(r.collected)) for r in rev_rows}

    bill_rows = (
        db.session.query(
            Bill.billing_year.label("year"),
            func.count(Bill.id).label("bill_count"),
            func.coalesce(func.sum(Bill.total_amount), 0).label("billed"),
            func.coalesce(func.sum(Bill.units_consumed), 0).label("units"),
        )
        .group_by(Bill.billing_year)
        .all()
    )
    bill_map = {
        int(r.year): (int(r.bill_count), Decimal(r.billed), Decimal(r.units))
        for r in bill_rows
    }

    years = sorted(set(rev_map.keys()) | set(bill_map.keys()), reverse=True)
    records = []
    grand_billed = Decimal("0.00")
    grand_collected = Decimal("0.00")
    for yr in years:
        b_cnt, billed, units = bill_map.get(yr, (0, Decimal("0.00"), Decimal("0.00")))
        tx_cnt, collected = rev_map.get(yr, (0, Decimal("0.00")))
        grand_billed += billed
        grand_collected += collected
        records.append({
            "year": yr,
            "bill_count": b_cnt,
            "units_consumed": units.quantize(Decimal("0.01")),
            "billed": billed.quantize(Decimal("0.01")),
            "tx_count": tx_cnt,
            "collected": collected.quantize(Decimal("0.01")),
        })

    return {
        "rows": records,
        "total_billed": grand_billed.quantize(Decimal("0.01")),
        "total_collected": grand_collected.quantize(Decimal("0.01")),
    }


def get_customer_billing_history_report(
    customer_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    query = db.session.query(Bill).join(Customer).join(Meter)
    if customer_id:
        query = query.filter(Bill.customer_id == customer_id)
    if start_date:
        query = query.filter(Bill.billing_date >= start_date)
    if end_date:
        query = query.filter(Bill.billing_date <= end_date)

    bills = query.order_by(Bill.billing_date.desc(), Bill.id.desc()).all()
    total_billed = sum((Decimal(b.total_amount) for b in bills), Decimal("0.00"))
    total_paid = sum((Decimal(b.amount_paid) for b in bills), Decimal("0.00"))
    total_balance = sum((Decimal(b.balance_due) for b in bills), Decimal("0.00"))
    return {
        "bills": bills,
        "total_billed": total_billed.quantize(Decimal("0.01")),
        "total_paid": total_paid.quantize(Decimal("0.01")),
        "total_balance": total_balance.quantize(Decimal("0.01")),
    }


def get_unpaid_bills_report(status_filter: Optional[str] = None) -> dict:
    query = db.session.query(Bill).join(Customer).join(Meter).filter(Bill.balance_due > 0)
    if status_filter in ("unpaid", "partial", "overdue"):
        query = query.filter(Bill.status == status_filter)
    bills = query.order_by(Bill.due_date.asc(), Bill.id.desc()).all()
    total_outstanding = sum((Decimal(b.balance_due) for b in bills), Decimal("0.00"))
    return {
        "bills": bills,
        "total_outstanding": total_outstanding.quantize(Decimal("0.01")),
    }


def get_electricity_consumption_report(
    year: Optional[int] = None,
    month: Optional[int] = None,
    category: Optional[str] = None,
) -> dict:
    query = db.session.query(MeterReading).join(Customer).join(Meter)
    if year:
        query = query.filter(MeterReading.billing_year == int(year))
    if month:
        query = query.filter(MeterReading.billing_month == int(month))
    if category:
        query = query.filter(Customer.customer_category == category)

    readings = query.order_by(
        MeterReading.billing_year.desc(),
        MeterReading.billing_month.desc(),
        MeterReading.units_consumed.desc(),
    ).all()
    total_units = sum((Decimal(r.units_consumed) for r in readings), Decimal("0.00"))
    return {
        "readings": readings,
        "total_units": total_units.quantize(Decimal("0.01")),
    }


def get_payment_transactions_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    method_id: Optional[int] = None,
) -> dict:
    query = db.session.query(Payment).join(Customer).join(Bill).join(PaymentMethod)
    if start_date:
        query = query.filter(func.date(Payment.payment_date) >= start_date)
    if end_date:
        query = query.filter(func.date(Payment.payment_date) <= end_date)
    if method_id:
        query = query.filter(Payment.payment_method_id == int(method_id))

    payments = query.order_by(Payment.payment_date.desc(), Payment.id.desc()).all()
    total_amount = sum((Decimal(p.amount) for p in payments), Decimal("0.00"))
    return {
        "payments": payments,
        "total_amount": total_amount.quantize(Decimal("0.01")),
    }
