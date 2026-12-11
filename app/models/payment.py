from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class PaymentMethod(TimestampMixin, db.Model):
    """Supported payment methods (Cash, Mobile Money, Bank Transfer, etc.)."""

    __tablename__ = "payment_methods"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    requires_reference: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="payment_method")

    def __repr__(self) -> str:
        return f"<PaymentMethod {self.code}>"


class Payment(TimestampMixin, db.Model):
    """Customer payment transaction linked to a bill."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_number: Mapped[str] = mapped_column(
        String(40), unique=True, nullable=False, index=True
    )
    bill_id: Mapped[int] = mapped_column(
        ForeignKey("bills.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    payment_method_id: Mapped[int] = mapped_column(
        ForeignKey("payment_methods.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    transaction_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    payer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    received_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    bill: Mapped["Bill"] = relationship("Bill", back_populates="payments")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="payments")
    payment_method: Mapped["PaymentMethod"] = relationship("PaymentMethod", back_populates="payments")
    receiver: Mapped[Optional["User"]] = relationship("User", foreign_keys=[received_by])

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payment_amount_positive"),
        Index("ix_payments_customer_date", "customer_id", "payment_date"),
    )

    def __repr__(self) -> str:
        return f"<Payment {self.receipt_number} amount={self.amount}>"
