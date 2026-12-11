from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlalchemy import func

from app.extensions import db
from app.models import Bill, MeterReading, SystemSetting
from app.services.exceptions import DuplicatePeriodError, NotFoundError, ValidationError


def compute_bill_amount(units_consumed: Decimal, price_per_kwh: Decimal) -> Decimal:
    """Compute Total Amount = Units Consumed * Price Per kWh rounded to 2 decimal places."""
    total = Decimal(units_consumed) * Decimal(price_per_kwh)
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_invoice_number(billing_year: int, billing_month: int) -> str:
    """Generate unique sequential invoice number for a billing period (e.g. INV-202612-0001)."""
    prefix = SystemSetting.get_value("invoice_prefix", "INV")
    period_tag = f"{prefix}-{billing_year:04d}{billing_month:02d}"
    count = (
        db.session.query(func.count(Bill.id))
        .filter(Bill.invoice_number.like(f"{period_tag}-%"))
        .scalar()
        or 0
    )
    seq = int(count) + 1
    while True:
        candidate = f"{period_tag}-{seq:04d}"
        if not db.session.query(Bill.id).filter_by(invoice_number=candidate).first():
            return candidate
        seq += 1


def _build_bill_from_reading(
    reading: MeterReading,
    *,
    billing_date: Optional[date] = None,
    due_days: Optional[int] = None,
    generated_by: Optional[int] = None,
    notes: Optional[str] = None,
) -> Bill:
    customer = reading.customer
    tariff = customer.tariff_plan
    if not tariff:
        raise ValidationError(f"Customer {customer.customer_number} has no tariff plan assigned.")

    b_date = billing_date or date.today()
    if due_days is None:
        raw_days = SystemSetting.get_value("default_due_days", "15")
        try:
            due_days = max(1, int(raw_days))
        except ValueError:
            due_days = 15
    d_date = b_date + timedelta(days=due_days)

    price = Decimal(tariff.price_per_kwh).quantize(Decimal("0.0001"))
    units = Decimal(reading.units_consumed).quantize(Decimal("0.01"))
    total = compute_bill_amount(units, price)

    return Bill(
        invoice_number=generate_invoice_number(reading.billing_year, reading.billing_month),
        customer_id=customer.id,
        meter_id=reading.meter_id,
        reading_id=reading.id,
        tariff_plan_id=tariff.id,
        billing_year=reading.billing_year,
        billing_month=reading.billing_month,
        previous_reading=reading.previous_reading,
        current_reading=reading.current_reading,
        units_consumed=units,
        price_per_kwh=price,
        total_amount=total,
        amount_paid=Decimal("0.00"),
        balance_due=total,
        billing_date=b_date,
        due_date=d_date,
        status="paid" if total == Decimal("0.00") else "unpaid",
        generated_by=generated_by,
        notes=(notes or "").strip() or None,
    )


def generate_bill_from_reading(
    reading_id: int,
    *,
    billing_date: Optional[date] = None,
    due_days: Optional[int] = None,
    generated_by: Optional[int] = None,
    notes: Optional[str] = None,
) -> Bill:
    """Generate a single monthly bill from an unbilled meter reading inside a DB transaction."""
    reading = db.session.get(MeterReading, reading_id)
    if not reading:
        raise NotFoundError("Meter reading not found.")

    if reading.bill is not None:
        raise DuplicatePeriodError(
            f"Bill {reading.bill.invoice_number} has already been generated for this reading."
        )

    existing_period = (
        db.session.query(Bill)
        .filter_by(
            meter_id=reading.meter_id,
            billing_year=reading.billing_year,
            billing_month=reading.billing_month,
        )
        .first()
    )
    if existing_period:
        raise DuplicatePeriodError(
            f"A bill already exists for meter {reading.meter.meter_number} for {reading.period_label}."
        )

    try:
        bill = _build_bill_from_reading(
            reading,
            billing_date=billing_date,
            due_days=due_days,
            generated_by=generated_by,
            notes=notes,
        )
        db.session.add(bill)
        db.session.commit()
        return bill
    except Exception:
        db.session.rollback()
        raise


def generate_bills_for_period(
    billing_year: int,
    billing_month: int,
    *,
    billing_date: Optional[date] = None,
    due_days: Optional[int] = None,
    generated_by: Optional[int] = None,
) -> list[Bill]:
    """Batch-generate bills for all unbilled meter readings in a given year and month."""
    unbilled_readings = (
        db.session.query(MeterReading)
        .outerjoin(Bill, Bill.reading_id == MeterReading.id)
        .filter(
            MeterReading.billing_year == int(billing_year),
            MeterReading.billing_month == int(billing_month),
            Bill.id.is_(None),
        )
        .order_by(MeterReading.id.asc())
        .all()
    )
    if not unbilled_readings:
        return []

    created: list[Bill] = []
    try:
        for reading in unbilled_readings:
            bill = _build_bill_from_reading(
                reading,
                billing_date=billing_date,
                due_days=due_days,
                generated_by=generated_by,
            )
            db.session.add(bill)
            db.session.flush()
            created.append(bill)
        db.session.commit()
        return created
    except Exception:
        db.session.rollback()
        raise


def sync_overdue_statuses() -> int:
    """Mark unpaid bills past due_date as overdue."""
    today = date.today()
    updated = (
        db.session.query(Bill)
        .filter(
            Bill.status == "unpaid",
            Bill.balance_due > Decimal("0.00"),
            Bill.due_date < today,
        )
        .update({"status": "overdue"}, synchronize_session=False)
    )
    if updated:
        db.session.commit()
    return updated
