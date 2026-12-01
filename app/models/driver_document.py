from datetime import date, datetime
from enum import IntEnum
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class DocumentType(IntEnum):
    DRIVING_LICENCE = 1
    AADHAAR_CARD = 2
    VEHICLE_RC = 3
    VEHICLE_INSURANCE = 4
    COMMERCIAL_PERMIT = 5
    POLLUTION_CERTIFICATE = 6


class VerificationStatus(IntEnum):
    PENDING = 1
    APPROVED = 2
    REJECTED = 3


class DriverDocument(Base):
    """KYC and vehicle compliance documents uploaded by drivers."""

    __tablename__ = "driver_documents"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    driver_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_type: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    document_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    licence_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    licence_document: Mapped[str | None] = mapped_column(String(255), nullable=True)
    licence_expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    verification_status: Mapped[int] = mapped_column(
        Integer,
        default=int(VerificationStatus.PENDING),
        index=True,
        nullable=False,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    driver: Mapped["User"] = relationship("User", back_populates="driver_documents")

