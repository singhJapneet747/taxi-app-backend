from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PlatformSetting(Base):
    """Singleton platform configuration settings managed by admins."""

    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    platform_name: Mapped[str] = mapped_column(String(100), default="Rydr", server_default="Rydr", nullable=False)
    support_email: Mapped[str] = mapped_column(String(255), default="support@rydr.local", server_default="support@rydr.local", nullable=False)
    support_phone: Mapped[str] = mapped_column(String(30), default="+91-1800-000-000", server_default="+91-1800-000-000", nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", server_default="INR", nullable=False)
    default_search_radius_km: Mapped[float] = mapped_column(Float, default=5.0, server_default="5.0", nullable=False)
    base_commission_percentage: Mapped[float] = mapped_column(Float, default=15.0, server_default="15.0", nullable=False)
    tax_percentage: Mapped[float] = mapped_column(Float, default=5.0, server_default="5.0", nullable=False)
    surge_multiplier: Mapped[float] = mapped_column(Float, default=1.0, server_default="1.0", nullable=False)
    auto_assign_driver: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    maintenance_mode: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
