from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class Customer(TimestampMixin, db.Model):
    """Electricity utility customer account."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    customer_number: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    customer_category: Mapped[str] = mapped_column(
        String(30), nullable=False, default="residential", index=True
    )
    tariff_plan_id: Mapped[int] = mapped_column(
        ForeignKey("tariff_plans.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    user: Mapped[Optional["User"]] = relationship(
        "User", back_populates="customer_profile", foreign_keys=[user_id]
    )
    tariff_plan: Mapped["TariffPlan"] = relationship("TariffPlan", back_populates="customers")
    meters: Mapped[list["Meter"]] = relationship(
        "Meter", back_populates="customer", cascade="all, delete-orphan"
    )
    readings: Mapped[list["MeterReading"]] = relationship("MeterReading", back_populates="customer")
    bills: Mapped[list["Bill"]] = relationship("Bill", back_populates="customer")
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="customer")

    __table_args__ = (
        CheckConstraint(
            "customer_category IN ('residential', 'commercial', 'industrial', 'institutional')",
            name="ck_customer_category_valid",
        ),
        Index("ix_customers_active_category", "is_active", "customer_category"),
    )

    @property
    def primary_meter(self) -> Optional["Meter"]:
        active = [m for m in self.meters if m.status == "active"]
        return active[0] if active else (self.meters[0] if self.meters else None)

    def __repr__(self) -> str:
        return f"<Customer {self.customer_number} - {self.full_name}>"


class Meter(TimestampMixin, db.Model):
    """Electricity meter assigned to a customer."""

    __tablename__ = "meters"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    meter_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    meter_type: Mapped[str] = mapped_column(String(30), nullable=False, default="digital")
    initial_reading: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    installation_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    location_notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", index=True
    )

    customer: Mapped["Customer"] = relationship("Customer", back_populates="meters")
    readings: Mapped[list["MeterReading"]] = relationship("MeterReading", back_populates="meter")
    bills: Mapped[list["Bill"]] = relationship("Bill", back_populates="meter")

    __table_args__ = (
        CheckConstraint("initial_reading >= 0", name="ck_meter_initial_reading_non_neg"),
        CheckConstraint(
            "meter_type IN ('digital', 'smart', 'analog', 'three_phase')",
            name="ck_meter_type_valid",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'faulty', 'disconnected')",
            name="ck_meter_status_valid",
        ),
    )

    def __repr__(self) -> str:
        return f"<Meter {self.meter_number} ({self.status})>"
