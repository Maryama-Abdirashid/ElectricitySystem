from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.extensions import db
from app.models import Meter, MeterReading
from app.services.exceptions import DuplicatePeriodError, NotFoundError, ValidationError


def _parse_decimal(value, field_name: str) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid decimal number.") from exc
    if dec < Decimal("0"):
        raise ValidationError(f"{field_name} cannot be negative.")
    return dec.quantize(Decimal("0.01"))


def get_suggested_previous_reading(meter_id: int) -> Decimal:
    """Return the latest recorded reading for a meter, or its initial reading."""
    meter = db.session.get(Meter, meter_id)
    if not meter:
        raise NotFoundError("Meter not found.")

    latest = (
        db.session.query(MeterReading)
        .filter_by(meter_id=meter_id)
        .order_by(MeterReading.billing_year.desc(), MeterReading.billing_month.desc())
        .first()
    )
    if latest:
        return Decimal(latest.current_reading).quantize(Decimal("0.01"))
    return Decimal(meter.initial_reading).quantize(Decimal("0.01"))


def record_meter_reading(
    *,
    meter_id: int,
    billing_year: int,
    billing_month: int,
    current_reading,
    previous_reading=None,
    reading_date: Optional[date] = None,
    recorded_by: Optional[int] = None,
    notes: Optional[str] = None,
) -> MeterReading:
    """Validate and record a monthly meter reading, preventing duplicate billing periods."""
    meter = db.session.get(Meter, meter_id)
    if not meter:
        raise NotFoundError("Meter not found.")
    if meter.status != "active":
        raise ValidationError(f"Meter {meter.meter_number} is {meter.status} and cannot accept readings.")
    if not meter.customer.is_active:
        raise ValidationError("Cannot record reading for an inactive customer.")

    if not (2000 <= int(billing_year) <= 2100) or not (1 <= int(billing_month) <= 12):
        raise ValidationError("Billing year and month must be valid.")

    existing = (
        db.session.query(MeterReading)
        .filter_by(
            meter_id=meter_id,
            billing_year=int(billing_year),
            billing_month=int(billing_month),
        )
        .first()
    )
    if existing:
        raise DuplicatePeriodError(
            f"A meter reading for {meter.meter_number} already exists for {int(billing_year):04d}-{int(billing_month):02d}."
        )

    prev_val = (
        _parse_decimal(previous_reading, "Previous reading")
        if previous_reading not in (None, "")
        else get_suggested_previous_reading(meter_id)
    )
    curr_val = _parse_decimal(current_reading, "Current reading")

    if curr_val < prev_val:
        raise ValidationError(
            f"Current reading ({curr_val}) cannot be less than previous reading ({prev_val})."
        )

    units_consumed = (curr_val - prev_val).quantize(Decimal("0.01"))

    try:
        reading = MeterReading(
            meter_id=meter.id,
            customer_id=meter.customer_id,
            billing_year=int(billing_year),
            billing_month=int(billing_month),
            previous_reading=prev_val,
            current_reading=curr_val,
            units_consumed=units_consumed,
            reading_date=reading_date or date.today(),
            recorded_by=recorded_by,
            notes=(notes or "").strip() or None,
        )
        db.session.add(reading)
        db.session.commit()
        return reading
    except Exception:
        db.session.rollback()
        raise
