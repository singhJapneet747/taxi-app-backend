from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.vehicle_category import VehicleCategory


class Booking(Base):
    """Ride booking model."""

    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    driver_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    vehicle_category_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehicle_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_vehicle_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    pickup_address: Mapped[str] = mapped_column(String(500), nullable=False)
    pickup_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    pickup_longitude: Mapped[float] = mapped_column(Float, nullable=False)

    dropoff_address: Mapped[str] = mapped_column(String(500), nullable=False)
    dropoff_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    dropoff_longitude: Mapped[float] = mapped_column(Float, nullable=False)

    distance_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    base_fare: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    additional_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    final_fare: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    coupon_code: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Status: pending -> searching -> accepted -> driver_assigned -> arrived -> in_progress -> completed | cancelled
    status: Mapped[str] = mapped_column(String(50), default="driver_assigned", nullable=False)
    otp: Mapped[str | None] = mapped_column(String(10), nullable=True)
    payment_status: Mapped[str] = mapped_column(String(30), default="pending", server_default="pending", nullable=False)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cancelled_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    route_polyline: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON-encoded list of [lat, lng]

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

    customer: Mapped["User"] = relationship("User", foreign_keys=[customer_id], back_populates="customer_bookings")
    driver: Mapped["User | None"] = relationship("User", foreign_keys=[driver_id], back_populates="driver_bookings")
    vehicle_category: Mapped["VehicleCategory | None"] = relationship("VehicleCategory")
