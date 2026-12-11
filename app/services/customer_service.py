from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from sqlalchemy import func

from app.extensions import db
from app.models import CUSTOMER_CATEGORIES, Customer, Meter, Role, TariffPlan, User
from app.services.exceptions import NotFoundError, ValidationError


def generate_customer_number() -> str:
    """Generate the next sequential unique customer number (e.g. CUST-0001)."""
    max_id = db.session.query(func.coalesce(func.max(Customer.id), 0)).scalar() or 0
    seq = int(max_id) + 1
    while True:
        candidate = f"CUST-{seq:04d}"
        exists = db.session.query(Customer.id).filter_by(customer_number=candidate).first()
        if not exists:
            return candidate
        seq += 1


def _parse_non_neg_decimal(value, field_name: str) -> Decimal:
    try:
        dec = Decimal(str(value if value not in (None, "") else "0"))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.") from exc
    if dec < Decimal("0"):
        raise ValidationError(f"{field_name} cannot be negative.")
    return dec.quantize(Decimal("0.01"))


def create_customer(
    *,
    full_name: str,
    email: str,
    phone: str,
    address: str,
    customer_category: str,
    tariff_plan_id: int,
    meter_number: str,
    meter_type: str = "digital",
    initial_reading=0,
    installation_date: Optional[date] = None,
    location_notes: Optional[str] = None,
    customer_number: Optional[str] = None,
    create_portal_account: bool = False,
    portal_username: Optional[str] = None,
    portal_password: Optional[str] = None,
    created_by: Optional[int] = None,
) -> Customer:
    """Register a new customer, assign an initial meter, and optionally create a login account."""
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    clean_phone = (phone or "").strip()
    clean_address = (address or "").strip()
    clean_cat = (customer_category or "").strip().lower()
    clean_meter = (meter_number or "").strip().upper()
    clean_cust_no = (customer_number or "").strip().upper() or generate_customer_number()

    if not all([clean_name, clean_email, clean_phone, clean_address, clean_meter]):
        raise ValidationError("Full name, email, phone, address, and meter number are required.")
    if clean_cat not in CUSTOMER_CATEGORIES:
        raise ValidationError("Invalid customer category.")

    tariff = db.session.get(TariffPlan, tariff_plan_id)
    if not tariff or not tariff.is_active:
        raise ValidationError("Selected tariff plan is invalid or inactive.")

    if db.session.query(Customer).filter(
        (Customer.email == clean_email) | (Customer.customer_number == clean_cust_no)
    ).first():
        raise ValidationError("A customer with that email or customer number already exists.")

    if db.session.query(Meter).filter_by(meter_number=clean_meter).first():
        raise ValidationError("A meter with that meter number is already registered.")

    init_reading_dec = _parse_non_neg_decimal(initial_reading, "Initial reading")

    try:
        linked_user_id = None
        if create_portal_account:
            uname = (portal_username or clean_email.split("@")[0]).strip().lower()
            pwd = (portal_password or "").strip()
            if len(pwd) < 6:
                raise ValidationError("Portal account password must be at least 6 characters.")
            if db.session.query(User).filter(
                (User.username == uname) | (User.email == clean_email)
            ).first():
                raise ValidationError("A user account with that username or email already exists.")
            customer_role = db.session.query(Role).filter_by(name="customer").first()
            if not customer_role:
                raise ValidationError("Customer role is not configured in database.")
            user = User(
                role_id=customer_role.id,
                username=uname,
                email=clean_email,
                full_name=clean_name,
                phone=clean_phone,
                is_active=True,
            )
            user.set_password(pwd)
            db.session.add(user)
            db.session.flush()
            linked_user_id = user.id

        customer = Customer(
            user_id=linked_user_id,
            customer_number=clean_cust_no,
            full_name=clean_name,
            email=clean_email,
            phone=clean_phone,
            address=clean_address,
            customer_category=clean_cat,
            tariff_plan_id=tariff.id,
            is_active=True,
            created_by=created_by,
        )
        db.session.add(customer)
        db.session.flush()

        meter = Meter(
            customer_id=customer.id,
            meter_number=clean_meter,
            meter_type=meter_type or "digital",
            initial_reading=init_reading_dec,
            installation_date=installation_date or date.today(),
            location_notes=(location_notes or "").strip() or None,
            status="active",
        )
        db.session.add(meter)
        db.session.commit()
        return customer
    except Exception:
        db.session.rollback()
        raise


def update_customer(
    customer_id: int,
    *,
    full_name: str,
    email: str,
    phone: str,
    address: str,
    customer_category: str,
    tariff_plan_id: int,
    is_active: bool = True,
) -> Customer:
    """Update an existing customer's profile and tariff assignment."""
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise NotFoundError("Customer not found.")

    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    clean_phone = (phone or "").strip()
    clean_address = (address or "").strip()
    clean_cat = (customer_category or "").strip().lower()

    if not all([clean_name, clean_email, clean_phone, clean_address]):
        raise ValidationError("Full name, email, phone, and address are required.")
    if clean_cat not in CUSTOMER_CATEGORIES:
        raise ValidationError("Invalid customer category.")

    tariff = db.session.get(TariffPlan, tariff_plan_id)
    if not tariff:
        raise ValidationError("Selected tariff plan does not exist.")

    dup_email = db.session.query(Customer).filter(
        Customer.id != customer_id, Customer.email == clean_email
    ).first()
    if dup_email:
        raise ValidationError("Another customer already uses that email address.")

    try:
        customer.full_name = clean_name
        customer.email = clean_email
        customer.phone = clean_phone
        customer.address = clean_address
        customer.customer_category = clean_cat
        customer.tariff_plan_id = tariff.id
        customer.is_active = is_active

        if customer.user:
            customer.user.full_name = clean_name
            customer.user.phone = clean_phone
            customer.user.is_active = is_active

        db.session.commit()
        return customer
    except Exception:
        db.session.rollback()
        raise


def add_meter_to_customer(
    customer_id: int,
    *,
    meter_number: str,
    meter_type: str = "digital",
    initial_reading=0,
    installation_date: Optional[date] = None,
    location_notes: Optional[str] = None,
) -> Meter:
    """Assign an additional electricity meter to an existing customer."""
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise NotFoundError("Customer not found.")

    clean_meter = (meter_number or "").strip().upper()
    if not clean_meter:
        raise ValidationError("Meter number is required.")
    if db.session.query(Meter).filter_by(meter_number=clean_meter).first():
        raise ValidationError("This meter number is already assigned.")

    init_dec = _parse_non_neg_decimal(initial_reading, "Initial reading")

    try:
        meter = Meter(
            customer_id=customer.id,
            meter_number=clean_meter,
            meter_type=meter_type or "digital",
            initial_reading=init_dec,
            installation_date=installation_date or date.today(),
            location_notes=(location_notes or "").strip() or None,
            status="active",
        )
        db.session.add(meter)
        db.session.commit()
        return meter
    except Exception:
        db.session.rollback()
        raise


def delete_or_deactivate_customer(customer_id: int, hard_delete: bool = False) -> str:
    """Deactivate a customer, or permanently delete only if no financial history exists."""
    customer = db.session.get(Customer, customer_id)
    if not customer:
        raise NotFoundError("Customer not found.")

    try:
        if hard_delete:
            if customer.readings or customer.bills or customer.payments:
                raise ValidationError(
                    "Cannot permanently delete a customer with meter readings, bills, or payments. Deactivate instead."
                )
            linked_user = customer.user
            db.session.delete(customer)
            if linked_user and linked_user.is_customer:
                db.session.delete(linked_user)
            db.session.commit()
            return "deleted"

        customer.is_active = False
        for meter in customer.meters:
            if meter.status == "active":
                meter.status = "inactive"
        if customer.user:
            customer.user.is_active = False
        db.session.commit()
        return "deactivated"
    except Exception:
        db.session.rollback()
        raise
