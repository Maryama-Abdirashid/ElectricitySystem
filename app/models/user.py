from datetime import datetime
from typing import Optional

from flask_login import UserMixin
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.base import TimestampMixin


class Role(TimestampMixin, db.Model):
    """User role model (admin, staff, customer)."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    users: Mapped[list["User"]] = relationship("User", back_populates="role")

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class User(UserMixin, TimestampMixin, db.Model):
    """System user account model supporting Admin, Staff, and Customer roles."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    role: Mapped["Role"] = relationship("Role", back_populates="users", lazy="joined")
    customer_profile: Mapped[Optional["Customer"]] = relationship(
        "Customer",
        back_populates="user",
        foreign_keys="Customer.user_id",
        uselist=False,
    )

    __table_args__ = (
        Index("ix_users_role_active", "role_id", "is_active"),
    )

    def set_password(self, password: str) -> None:
        """Hash and store a user password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify plaintext password against stored hash."""
        return check_password_hash(self.password_hash, password)

    @property
    def role_name(self) -> str:
        return self.role.name if self.role else ""

    @property
    def is_admin(self) -> bool:
        return self.role_name == "admin"

    @property
    def is_staff(self) -> bool:
        return self.role_name == "staff"

    @property
    def is_customer(self) -> bool:
        return self.role_name == "customer"

    def has_role(self, *roles: str) -> bool:
        return self.role_name in roles

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role_name})>"
