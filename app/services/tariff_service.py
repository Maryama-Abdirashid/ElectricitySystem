from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.extensions import db
from app.models import CUSTOMER_CATEGORIES, TariffPlan
from app.services.exceptions import NotFoundError, ValidationError


def _parse_positive_decimal(value, field_name: str) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.") from exc
    if dec <= Decimal("0"):
        raise ValidationError(f"{field_name} must be greater than zero.")
    return dec.quantize(Decimal("0.0001"))


def create_tariff(
    *,
    name: str,
    code: str,
    customer_category: str,
    price_per_kwh,
    description: Optional[str] = None,
    effective_from: Optional[date] = None,
    is_active: bool = True,
    is_default: bool = False,
    created_by: Optional[int] = None,
) -> TariffPlan:
    """Create a new electricity tariff plan."""
    clean_name = (name or "").strip()
    clean_code = (code or "").strip().upper()
    clean_cat = (customer_category or "").strip().lower()

    if not clean_name or not clean_code:
        raise ValidationError("Tariff name and code are required.")
    if clean_cat not in CUSTOMER_CATEGORIES:
        raise ValidationError("Invalid customer category.")

    rate = _parse_positive_decimal(price_per_kwh, "Price per kWh")

    if db.session.query(TariffPlan).filter(
        (TariffPlan.name == clean_name) | (TariffPlan.code == clean_code)
    ).first():
        raise ValidationError("A tariff plan with this name or code already exists.")

    try:
        if is_default:
            db.session.query(TariffPlan).filter_by(
                customer_category=clean_cat, is_default=True
            ).update({"is_default": False})

        tariff = TariffPlan(
            name=clean_name,
            code=clean_code,
            customer_category=clean_cat,
            price_per_kwh=rate,
            description=(description or "").strip() or None,
            effective_from=effective_from or date.today(),
            is_active=is_active,
            is_default=is_default,
            created_by=created_by,
        )
        db.session.add(tariff)
        db.session.commit()
        return tariff
    except Exception:
        db.session.rollback()
        raise


def update_tariff(
    tariff_id: int,
    *,
    name: str,
    code: str,
    customer_category: str,
    price_per_kwh,
    description: Optional[str] = None,
    effective_from: Optional[date] = None,
    is_active: bool = True,
    is_default: bool = False,
) -> TariffPlan:
    """Update an existing tariff plan and pricing."""
    tariff = db.session.get(TariffPlan, tariff_id)
    if not tariff:
        raise NotFoundError("Tariff plan not found.")

    clean_name = (name or "").strip()
    clean_code = (code or "").strip().upper()
    clean_cat = (customer_category or "").strip().lower()

    if not clean_name or not clean_code:
        raise ValidationError("Tariff name and code are required.")
    if clean_cat not in CUSTOMER_CATEGORIES:
        raise ValidationError("Invalid customer category.")

    rate = _parse_positive_decimal(price_per_kwh, "Price per kWh")

    duplicate = db.session.query(TariffPlan).filter(
        TariffPlan.id != tariff_id,
        (TariffPlan.name == clean_name) | (TariffPlan.code == clean_code),
    ).first()
    if duplicate:
        raise ValidationError("Another tariff plan already uses that name or code.")

    try:
        if is_default:
            db.session.query(TariffPlan).filter(
                TariffPlan.customer_category == clean_cat,
                TariffPlan.id != tariff_id,
                TariffPlan.is_default.is_(True),
            ).update({"is_default": False})

        tariff.name = clean_name
        tariff.code = clean_code
        tariff.customer_category = clean_cat
        tariff.price_per_kwh = rate
        tariff.description = (description or "").strip() or None
        if effective_from:
            tariff.effective_from = effective_from
        tariff.is_active = is_active
        tariff.is_default = is_default
        db.session.commit()
        return tariff
    except Exception:
        db.session.rollback()
        raise
