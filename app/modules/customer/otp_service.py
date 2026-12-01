import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import response
from app.models.otp import Otp, OtpPurpose


def generate_otp(
    db: Session,
    *,
    identifier: str,
    user_type: str,
    purpose: OtpPurpose,
    user_id: int | None = None,
    expiry_minutes: int = 5,
) -> str:
    """Invalidate prior unused OTPs for this target and create a new 6-digit OTP."""
    db.execute(
        update(Otp)
        .where(
            Otp.identifier == identifier,
            Otp.user_type == user_type,
            Otp.purpose == purpose.value,
            Otp.is_used.is_(False),
        )
        .values(is_used=True)
    )

    otp_code = str(secrets.randbelow(900000) + 100000)
    otp_record = Otp(
        user_id=user_id,
        identifier=identifier,
        user_type=user_type,
        purpose=purpose.value,
        otp=otp_code,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes),
        is_verified=False,
        is_used=False,
    )
    db.add(otp_record)
    db.commit()
    db.refresh(otp_record)
    return otp_code


def verify_otp(
    db: Session,
    *,
    identifier: str,
    user_type: str,
    purpose: OtpPurpose,
    otp_code: str,
) -> tuple[Otp | None, str | None]:
    """Verify the latest unused OTP for an identifier and mark it verified."""
    otp_record = db.execute(
        select(Otp)
        .where(
            Otp.identifier == identifier,
            Otp.user_type == user_type,
            Otp.purpose == purpose.value,
            Otp.is_used.is_(False),
        )
        .order_by(Otp.id.desc())
    ).scalar_one_or_none()

    if not otp_record or otp_record.otp != otp_code:
        return None, response.INCORRECT_OTP

    expires_at = otp_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at < datetime.now(timezone.utc):
        return None, response.OTP_EXPIRED

    if otp_record.is_verified:
        return None, response.OTP_ALREADY_USED

    otp_record.is_verified = True
    db.commit()
    db.refresh(otp_record)
    return otp_record, None


def get_valid_verified_otp(
    db: Session,
    *,
    otp_id: int,
    identifier: str,
    user_type: str,
    purpose: OtpPurpose,
) -> Otp | None:
    """Return a verified, unused OTP matching the reset token claims."""
    return db.execute(
        select(Otp).where(
            Otp.id == otp_id,
            Otp.identifier == identifier,
            Otp.user_type == user_type,
            Otp.purpose == purpose.value,
            Otp.is_verified.is_(True),
            Otp.is_used.is_(False),
        )
    ).scalar_one_or_none()


def mark_otp_used(db: Session, otp_record: Otp) -> None:
    """Mark an OTP record as consumed so its reset token cannot be reused."""
    otp_record.is_used = True
    db.commit()
