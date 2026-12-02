from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.platform_setting import PlatformSetting
from app.models.support_ticket import SupportTicket
from app.models.user import User, UserRole
from app.modules.admin_api.schema import (
    AdminDriverVerifyRequest,
    PlatformSettingsUpdateRequest,
)
from app.modules.auth.service import serialize_auth_user
from app.modules.booking.service import serialize_booking
from app.modules.driver.service import serialize_driver_profile
from app.services.notifications import create_notification


def list_drivers(
    db: Session,
    *,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    filters = [User.role == int(UserRole.RIDER)]

    if status_filter and status_filter.strip():
        sf = status_filter.strip().lower()
        if sf in ("pending", "approved", "rejected"):
            filters.append(User.verification_status == sf)
        elif sf == "online":
            filters.append(User.is_online.is_(True))
        elif sf == "offline":
            filters.append(User.is_online.is_(False))
        elif sf == "active":
            filters.append(User.is_active.is_(True))
        elif sf == "inactive":
            filters.append(User.is_active.is_(False))

    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
                User.license_number.ilike(term),
            )
        )

    total = db.scalar(select(func.count(User.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    drivers = list(
        db.scalars(
            select(User)
            .where(*filters)
            .order_by(User.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {
        "results": [serialize_driver_profile(db, d) for d in drivers],
        "count": total,
    }


def verify_driver(
    db: Session,
    *,
    driver_id: int,
    payload: AdminDriverVerifyRequest,
) -> Dict[str, Any]:
    driver = db.get(User, driver_id)
    if not driver or int(driver.role) != int(UserRole.RIDER):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found",
        )

    if payload.status == "approved":
        driver.is_verified = True
        driver.verification_status = "approved"
        driver.rejection_reason = None
        notif_title = "Driver Verification Approved"
        notif_msg = "Your driver account has been approved. You can now go online and accept rides."
    else:
        driver.is_verified = False
        driver.is_online = False
        driver.verification_status = "rejected"
        driver.rejection_reason = payload.reason.strip() if payload.reason else None
        notif_title = "Driver Verification Rejected"
        reason_suffix = f" Reason: {driver.rejection_reason}" if driver.rejection_reason else ""
        notif_msg = f"Your driver verification was rejected.{reason_suffix}"

    create_notification(
        db,
        user_id=driver.id,
        title=notif_title,
        message=notif_msg,
        notification_type="verification",
        reference_id=driver.id,
    )
    db.commit()
    db.refresh(driver)
    return serialize_driver_profile(db, driver)


def get_dashboard_stats(db: Session, admin_user: User) -> Dict[str, Any]:
    total_customers = db.scalar(
        select(func.count(User.id)).where(User.role == int(UserRole.CUSTOMER))
    ) or 0
    total_drivers = db.scalar(
        select(func.count(User.id)).where(User.role == int(UserRole.RIDER))
    ) or 0
    verified_drivers = db.scalar(
        select(func.count(User.id)).where(
            User.role == int(UserRole.RIDER), User.is_verified.is_(True)
        )
    ) or 0
    pending_drivers = db.scalar(
        select(func.count(User.id)).where(
            User.role == int(UserRole.RIDER),
            User.verification_status == "pending",
        )
    ) or 0
    online_drivers = db.scalar(
        select(func.count(User.id)).where(
            User.role == int(UserRole.RIDER), User.is_online.is_(True)
        )
    ) or 0

    total_bookings = db.scalar(select(func.count(Booking.id))) or 0
    active_bookings = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.status.in_(
                ["pending", "searching", "accepted", "driver_assigned", "arrived", "in_progress"]
            )
        )
    ) or 0
    completed_bookings = db.scalar(
        select(func.count(Booking.id)).where(Booking.status == "completed")
    ) or 0
    cancelled_bookings = db.scalar(
        select(func.count(Booking.id)).where(Booking.status == "cancelled")
    ) or 0

    total_revenue = db.scalar(
        select(func.coalesce(func.sum(Booking.final_fare), 0.0)).where(
            Booking.status == "completed"
        )
    ) or 0.0

    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    today_revenue = db.scalar(
        select(func.coalesce(func.sum(Booking.final_fare), 0.0)).where(
            Booking.status == "completed",
            Booking.created_at >= start_of_day,
        )
    ) or 0.0

    open_tickets = db.scalar(
        select(func.count(SupportTicket.id)).where(
            SupportTicket.status.in_(["open", "in_progress"])
        )
    ) or 0

    recent = list(
        db.scalars(select(Booking).order_by(Booking.id.desc()).limit(5)).all()
    )

    return {
        "total_customers": int(total_customers),
        "total_drivers": int(total_drivers),
        "verified_drivers": int(verified_drivers),
        "pending_drivers": int(pending_drivers),
        "online_drivers": int(online_drivers),
        "total_bookings": int(total_bookings),
        "active_bookings": int(active_bookings),
        "completed_bookings": int(completed_bookings),
        "cancelled_bookings": int(cancelled_bookings),
        "total_revenue": round(float(total_revenue), 2),
        "today_revenue": round(float(today_revenue), 2),
        "open_support_tickets": int(open_tickets),
        "recent_bookings": [serialize_booking(b, viewer=admin_user) for b in recent],
    }


def list_customers(
    db: Session,
    *,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    filters = [User.role == int(UserRole.CUSTOMER)]

    if status_filter and status_filter.strip():
        sf = status_filter.strip().lower()
        if sf == "active":
            filters.append(User.is_active.is_(True))
        elif sf == "inactive":
            filters.append(User.is_active.is_(False))

    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
            )
        )

    total = db.scalar(select(func.count(User.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    users = list(
        db.scalars(
            select(User)
            .where(*filters)
            .order_by(User.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {
        "results": [serialize_auth_user(u) for u in users],
        "count": total,
    }


def list_all_bookings(
    db: Session,
    *,
    admin_user: User,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    filters = []
    if status_filter and status_filter.strip():
        filters.append(Booking.status == status_filter.strip().lower())
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Booking.pickup_address.ilike(term),
                Booking.dropoff_address.ilike(term),
            )
        )

    total = db.scalar(select(func.count(Booking.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = list(
        db.scalars(
            select(Booking)
            .where(*filters)
            .order_by(Booking.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {
        "results": [serialize_booking(b, viewer=admin_user) for b in items],
        "count": total,
    }


def get_or_create_settings(db: Session) -> PlatformSetting:
    setting = db.scalars(select(PlatformSetting).order_by(PlatformSetting.id.asc())).first()
    if not setting:
        setting = PlatformSetting()
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def update_settings(
    db: Session, payload: PlatformSettingsUpdateRequest
) -> PlatformSetting:
    setting = get_or_create_settings(db)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(setting, field, value)
    db.commit()
    db.refresh(setting)
    return setting
