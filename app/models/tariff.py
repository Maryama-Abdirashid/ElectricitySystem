from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin

CUSTOMER_CATEGORIES = ("residential", "commercial", "industrial", "institutional")


class TariffPlan(TimestampMixin, db.Model):
    """Electricity tariff pricing plans per customer category."""

    __tablename__ = "tariff_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    customer_category: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    customers: Mapped[list["Customer"]] = relationship("Customer", back_populates="tariff_plan")
    bills: Mapped[list["Bill"]] = relationship("Bill", back_populates="tariff_plan")

    __table_args__ = (
        CheckConstraint("price_per_kwh > 0", name="ck_tariff_price_positive"),
        CheckConstraint(
            "customer_category IN ('residential', 'commercial', 'industrial', 'institutional')",
            name="ck_tariff_category_valid",
        ),
        Index("ix_tariff_category_active", "customer_category", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<TariffPlan {self.code}: {self.price_per_kwh}/kWh>"
