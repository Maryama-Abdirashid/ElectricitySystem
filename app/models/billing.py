from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class MeterReading(TimestampMixin, db.Model):
    """Monthly electricity meter reading record."""

    __tablename__ = "meter_readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    billing_year: Mapped[int] = mapped_column(Integer, nullable=False)
    billing_month: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_reading: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    current_reading: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    units_consumed: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reading_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, index=True)
    recorded_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    meter: Mapped["Meter"] = relationship("Meter", back_populates="readings")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="readings")
    bill: Mapped[Optional["Bill"]] = relationship(
        "Bill", back_populates="reading", uselist=False
    )
    recorder: Mapped[Optional["User"]] = relationship("User", foreign_keys=[recorded_by])

    __table_args__ = (
        UniqueConstraint("meter_id", "billing_year", "billing_month", name="uq_meter_reading_period"),
        CheckConstraint("billing_year BETWEEN 2000 AND 2100", name="ck_reading_year_valid"),
        CheckConstraint("billing_month BETWEEN 1 AND 12", name="ck_reading_month_valid"),
        CheckConstraint("previous_reading >= 0", name="ck_reading_prev_non_neg"),
        CheckConstraint("current_reading >= previous_reading", name="ck_reading_curr_ge_prev"),
        CheckConstraint(
            "units_consumed = current_reading - previous_reading AND units_consumed >= 0",
            name="ck_reading_units_formula",
        ),
        Index("ix_readings_period", "billing_year", "billing_month"),
    )

    @property
    def period_label(self) -> str:
        return f"{self.billing_year:04d}-{self.billing_month:02d}"

    def __repr__(self) -> str:
        return f"<MeterReading meter={self.meter_id} period={self.period_label} units={self.units_consumed}>"


class Bill(TimestampMixin, db.Model):
    """Monthly electricity bill / invoice."""

    __tablename__ = "bills"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_number: Mapped[str] = mapped_column(
        String(40), unique=True, nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    meter_id: Mapped[int] = mapped_column(
        ForeignKey("meters.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    reading_id: Mapped[int] = mapped_column(
        ForeignKey("meter_readings.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    tariff_plan_id: Mapped[int] = mapped_column(
        ForeignKey("tariff_plans.id", ondelete="RESTRICT"), nullable=False
    )
    billing_year: Mapped[int] = mapped_column(Integer, nullable=False)
    billing_month: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_reading: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    current_reading: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    units_consumed: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    balance_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    billing_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, index=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unpaid", index=True
    )
    generated_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="bills")
    meter: Mapped["Meter"] = relationship("Meter", back_populates="bills")
    reading: Mapped["MeterReading"] = relationship("MeterReading", back_populates="bill")
    tariff_plan: Mapped["TariffPlan"] = relationship("TariffPlan", back_populates="bills")
    payments: Mapped[list["Payment"]] = relationship(
        "Payment", back_populates="bill", order_by="Payment.payment_date.desc()"
    )
    generator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[generated_by])

    __table_args__ = (
        UniqueConstraint("meter_id", "billing_year", "billing_month", name="uq_bill_meter_period"),
        CheckConstraint("billing_year BETWEEN 2000 AND 2100", name="ck_bill_year_valid"),
        CheckConstraint("billing_month BETWEEN 1 AND 12", name="ck_bill_month_valid"),
        CheckConstraint("units_consumed >= 0", name="ck_bill_units_non_neg"),
        CheckConstraint("price_per_kwh > 0", name="ck_bill_price_positive"),
        CheckConstraint("total_amount >= 0", name="ck_bill_total_non_neg"),
        CheckConstraint("amount_paid >= 0 AND amount_paid <= total_amount", name="ck_bill_paid_bounds"),
        CheckConstraint("balance_due >= 0", name="ck_bill_balance_non_neg"),
        CheckConstraint(
            "status IN ('unpaid', 'partial', 'paid', 'overdue')",
            name="ck_bill_status_valid",
        ),
        Index("ix_bills_period", "billing_year", "billing_month"),
        Index("ix_bills_customer_status", "customer_id", "status"),
    )

    @property
    def period_label(self) -> str:
        return f"{self.billing_year:04d}-{self.billing_month:02d}"

    @property
    def is_overdue(self) -> bool:
        return self.balance_due > Decimal("0.00") and self.due_date < date.today()

    def __repr__(self) -> str:
        return f"<Bill {self.invoice_number} total={self.total_amount} status={self.status}>"
