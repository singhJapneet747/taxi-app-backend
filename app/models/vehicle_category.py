from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.vehicle import Vehicle


class VehicleCategory(Base):
    """Vehicle category master table (e.g. Scooter, Motorcycle, Hatchback, SUV)."""

    __tablename__ = "vehicle_categories"
    __table_args__ = (
        UniqueConstraint("vehicle_type", "category_name", name="uq_vehicle_categories_type_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    slug: Mapped[str | None] = mapped_column(String(50), unique=True, index=True, nullable=True)
    vehicle_type: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    category_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    seating_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_fare: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    per_km_rate: Mapped[float] = mapped_column(Float, default=12.0, nullable=False)
    per_minute_rate: Mapped[float] = mapped_column(Float, default=1.5, nullable=False)
    minimum_fare: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    icon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    vehicles: Mapped[list["Vehicle"]] = relationship(
        "Vehicle",
        back_populates="category",
    )

