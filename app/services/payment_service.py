from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

from sqlalchemy import func

from app.extensions import db
from app.models import Bill, Payment, PaymentMethod, SystemSetting
from app.services.exceptions import NotFoundError, ValidationError


def generate_receipt_number() -> str:
    """Generate a unique sequential payment receipt number (e.g. RCP-202612-0001)."""
    prefix = SystemSetting.get_value("receipt_prefix", "RCP")
    now = datetime.now(timezone.utc)
    period_tag = f"{prefix}-{now.strftime('%Y%m')}"
    count = (
        db.session.query(func.count(Payment.id))
        .filter(Payment.receipt_number.like(f"{period_tag}-%"))
        .scalar()
        or 0
    )
    seq = int(count) + 1
    while True:
        candidate = f"{period_tag}-{seq:04d}"
        if not db.session.query(Payment.id).filter_by(receipt_number=candidate).first():
            return candidate
        seq += 1


def _parse_payment_amount(amount_raw) -> Decimal:
    try:
        amt = Decimal(str(amount_raw))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError("Payment amount must be a valid number.") from exc
    if amt <= Decimal("0.00"):
        raise ValidationError("Payment amount must be greater than zero.")
    return amt.quantize(Decimal("0.01"))


def record_payment(
    *,
    bill_id: int,
    payment_method_id: int,
    amount,
    transaction_reference: Optional[str] = None,
    payer_phone: Optional[str] = None,
    received_by: Optional[int] = None,
    notes: Optional[str] = None,
) -> Payment:
    """Record a payment atomically using row-level locking on the target bill."""
    pay_amount = _parse_payment_amount(amount)
    method = db.session.get(PaymentMethod, payment_method_id)
    if not method or not method.is_active:
        raise ValidationError("Selected payment method is invalid or inactive.")

    clean_ref = (transaction_reference or "").strip() or None
    clean_phone = (payer_phone or "").strip() or None

    if method.requires_reference and not clean_ref:
        raise ValidationError(
            f"Transaction reference is required for {method.name} payments."
        )
    if method.code == "mobile_money" and not clean_phone:
        raise ValidationError("Payer mobile number is required for Mobile Money payments.")

    try:
        bill = (
            db.session.query(Bill)
            .filter_by(id=bill_id)
            .with_for_update()
            .first()
        )
        if not bill:
            raise NotFoundError("Bill not found.")

        current_balance = Decimal(bill.balance_due).quantize(Decimal("0.01"))
        if current_balance <= Decimal("0.00") or bill.status == "paid":
            raise ValidationError(f"Invoice {bill.invoice_number} is already fully paid.")

        if pay_amount > current_balance:
            raise ValidationError(
                f"Payment amount ({pay_amount}) exceeds remaining balance ({current_balance})."
            )

        new_paid = (Decimal(bill.amount_paid) + pay_amount).quantize(Decimal("0.01"))
        new_balance = (Decimal(bill.total_amount) - new_paid).quantize(Decimal("0.01"))

        bill.amount_paid = new_paid
        bill.balance_due = new_balance
        bill.status = "paid" if new_balance == Decimal("0.00") else "partial"

        payment = Payment(
            receipt_number=generate_receipt_number(),
            bill_id=bill.id,
            customer_id=bill.customer_id,
            payment_method_id=method.id,
            amount=pay_amount,
            payment_date=datetime.now(timezone.utc),
            transaction_reference=clean_ref,
            payer_phone=clean_phone,
            received_by=received_by,
            notes=(notes or "").strip() or None,
        )
        db.session.add(payment)
        db.session.commit()
        return payment
    except Exception:
        db.session.rollback()
        raise
