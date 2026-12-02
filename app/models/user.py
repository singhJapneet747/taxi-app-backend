from datetime import datetime
from decimal import Decimal
from enum import IntEnum
from typing import TYPE_CHECKING, List

from sqlalchemy import (
    Boolean,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.saved_address import SavedAddress
    from app.models.booking import Booking

    from app.models.driver_document import DriverDocument
    from app.models.vehicle import Vehicle


class UserRole(IntEnum):
    ADMIN = 0
    CUSTOMER = 1
    RIDER = 2


class User(Base):
    """Shared user account model across customer, rider, and admin roles."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", "role", name="uq_users_email_role"),
        UniqueConstraint("phone", "role", name="uq_users_phone_role"),
    )

    # --- Core Identity & Auth ---
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False, 
    )
    full_name: Mapped[str] = mapped_column(
        String(201),
        Computed("trim(first_name || ' ' || last_name)", persisted=True),
    )

    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Integer,
        nullable=False
    )

    # --- Account Status & Verification ---
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        nullable=False,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # --- Profile & Location Fields ---
    profile_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    language: Mapped[str | None] = mapped_column(String(50), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    referral_code: Mapped[str | None] = mapped_column(
        String(20),
        unique=True,
        index=True,
        nullable=True,
    )
    referred_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_online: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wallet_balance: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    
    # Driver-specific location & vehicle fields
    license_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    current_latitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    current_longitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    last_location_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rating: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    vehicle_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    vehicle_plate: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Relationships
    saved_addresses: Mapped[List["SavedAddress"]] = relationship(
        "SavedAddress", back_populates="user", cascade="all, delete-orphan"
    )
    customer_bookings: Mapped[List["Booking"]] = relationship(
        "Booking", foreign_keys="Booking.customer_id", back_populates="customer"
    )
    driver_bookings: Mapped[List["Booking"]] = relationship(
        "Booking", foreign_keys="Booking.driver_id", back_populates="driver"
    )

    # --- Timestamps ---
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
        back_populates="driver",
        cascade="all, delete-orphan",
    )
    driver_documents: Mapped[list["DriverDocument"]] = relationship(
        "DriverDocument",
        back_populates="driver",
        cascade="all, delete-orphan",
    )
