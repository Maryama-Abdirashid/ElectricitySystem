from typing import Optional

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class SystemSetting(TimestampMixin, db.Model):
    """Configurable system settings stored in PostgreSQL."""

    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    setting_key: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    setting_value: Mapped[str] = mapped_column(Text, nullable=False)
    setting_type: Mapped[str] = mapped_column(String(20), nullable=False, default="string")
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    updater: Mapped[Optional["User"]] = relationship("User", foreign_keys=[updated_by])

    __table_args__ = (
        CheckConstraint(
            "setting_type IN ('string', 'integer', 'decimal', 'boolean')",
            name="ck_setting_type_valid",
        ),
    )

    @classmethod
    def get_value(cls, key: str, default: str = "") -> str:
        setting = db.session.query(cls).filter_by(setting_key=key).first()
        return setting.setting_value if setting else default

    def __repr__(self) -> str:
        return f"<SystemSetting {self.setting_key}={self.setting_value}>"
