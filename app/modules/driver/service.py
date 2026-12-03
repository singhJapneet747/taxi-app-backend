import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import response
from app.core.file_upload import DOCUMENT_EXTENSIONS, upload_file
from app.core.security import hash_password
from app.models.booking import Booking
from app.models.booking_rejection import BookingRejection
from app.models.driver_document import DocumentType, DriverDocument, VerificationStatus
from app.models.driver_location import DriverLocationLog
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle
from app.modules.auth.schema import AuthLoginRequest
from app.modules.auth.service import (
    authenticate_login,
    issue_token_pair,
    role_to_str,
    split_full_name,
)
from app.modules.booking.service import serialize_booking
from app.modules.customer import helper as customer_helper
from app.modules.customer import service as customer_service
from app.modules.driver.schema import DriverLocationUpdateRequest, DriverRegisterRequest
from app.modules.vehicle.service import serialize_vehicle
from app.services.geo_utils import haversine_distance_km, validate_coordinates
from app.services.notifications import create_notification

_DOC_TYPE_ALIASES = {
    "1": DocumentType.DRIVING_LICENCE,
    "driving_licence": DocumentType.DRIVING_LICENCE,
    "driving_license": DocumentType.DRIVING_LICENCE,
    "license": DocumentType.DRIVING_LICENCE,
    "licence": DocumentType.DRIVING_LICENCE,
    "dl": DocumentType.DRIVING_LICENCE,
    "2": DocumentType.AADHAAR_CARD,
    "aadhaar_card": DocumentType.AADHAAR_CARD,
    "aadhaar": DocumentType.AADHAAR_CARD,
    "id_card": DocumentType.AADHAAR_CARD,
    "3": DocumentType.VEHICLE_RC,
    "vehicle_rc": DocumentType.VEHICLE_RC,
    "rc": DocumentType.VEHICLE_RC,
    "registration": DocumentType.VEHICLE_RC,
    "4": DocumentType.VEHICLE_INSURANCE,
    "vehicle_insurance": DocumentType.VEHICLE_INSURANCE,
    "insurance": DocumentType.VEHICLE_INSURANCE,
    "5": DocumentType.COMMERCIAL_PERMIT,
    "commercial_permit": DocumentType.COMMERCIAL_PERMIT,
    "permit": DocumentType.COMMERCIAL_PERMIT,
    "6": DocumentType.POLLUTION_CERTIFICATE,
    "pollution_certificate": DocumentType.POLLUTION_CERTIFICATE,
    "puc": DocumentType.POLLUTION_CERTIFICATE,
}


def parse_document_type(raw_value: str | int) -> DocumentType:
    key = str(raw_value).strip().lower().replace("-", "_").replace(" ", "_")
    if key in _DOC_TYPE_ALIASES:
        return _DOC_TYPE_ALIASES[key]
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=(
            "Invalid document_type. Allowed values: driving_licence, aadhaar_card, "
            "vehicle_rc, vehicle_insurance, commercial_permit, pollution_certificate (or 1-6)"
        ),
    )


def serialize_driver_document(doc: DriverDocument) -> Dict[str, Any]:
    doc_type_name = DocumentType(doc.document_type).name.lower() if doc.document_type in DocumentType._value2member_map_ else str(doc.document_type)
    ver_name = (
        VerificationStatus(doc.verification_status).name.lower()
        if doc.verification_status in VerificationStatus._value2member_map_
        else "pending"
    )
    return {
        "id": doc.id,
        "driver_id": doc.driver_id,
        "document_type": doc.document_type,
        "document_type_name": doc_type_name,
        "document_number": doc.document_number,
        "licence_number": doc.licence_number,
        "date_of_birth": doc.date_of_birth,
        "file_url": doc.licence_document,
        "licence_document": doc.licence_document,
        "licence_expiry_date": doc.licence_expiry_date,
        "verification_status": doc.verification_status,
        "status": ver_name,
        "rejection_reason": doc.rejection_reason,
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
    }


def serialize_driver_profile(db: Session, driver: User) -> Dict[str, Any]:
    docs = list(
        db.scalars(
            select(DriverDocument)
            .where(DriverDocument.driver_id == driver.id)
            .order_by(DriverDocument.id.desc())
        ).all()
    )
    vehicles = list(
        db.scalars(
            select(Vehicle)
            .where(Vehicle.driver_id == driver.id)
            .order_by(Vehicle.id.desc())
        ).all()
    )
    total_rides = db.scalar(
        select(func.count(Booking.id)).where(Booking.driver_id == driver.id)
    ) or 0
    completed_rides = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.driver_id == driver.id,
            Booking.status == "completed",
        )
    ) or 0
    total_earnings = db.scalar(
        select(func.coalesce(func.sum(Booking.final_fare), 0.0)).where(
            Booking.driver_id == driver.id,
            Booking.status == "completed",
        )
    ) or 0.0

    return {
        "id": driver.id,
        "first_name": driver.first_name,
        "last_name": driver.last_name,
        "full_name": driver.full_name or f"{driver.first_name} {driver.last_name}".strip(),
        "email": driver.email,
        "phone": driver.phone,
        "role": role_to_str(driver.role),
        "is_active": driver.is_active,
        "is_verified": driver.is_verified,
        "verification_status": driver.verification_status or ("approved" if driver.is_verified else "pending"),
        "rejection_reason": driver.rejection_reason,
        "is_online": driver.is_online,
        "license_number": driver.license_number,
        "rating": float(driver.rating) if driver.rating is not None else 5.0,
        "vehicle_model": driver.vehicle_model,
        "vehicle_plate": driver.vehicle_plate,
        "current_latitude": driver.current_latitude,
        "current_longitude": driver.current_longitude,
        "wallet_balance": float(driver.wallet_balance) if driver.wallet_balance is not None else 0.0,
        "profile_image_url": driver.profile_image_url,
        "total_rides": int(total_rides),
        "completed_rides": int(completed_rides),
        "total_earnings": round(float(total_earnings), 2),
        "documents": [serialize_driver_document(d) for d in docs],
        "vehicles": [serialize_vehicle(v) for v in vehicles],
        "created_at": driver.created_at,
    }


def register_driver(db: Session, payload: DriverRegisterRequest) -> Dict[str, Any]:
    """Register a new driver account and return DriverProfile + access/refresh JWTs."""
    email = customer_helper.normalize_email(payload.email)
    phone = customer_helper.normalize_phone(payload.phone)
    role = UserRole.RIDER

    if customer_service.get_user_by_email(db, email=email, role=role):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.EMAIL_ALREADY_REGISTERED,
        )

    if customer_service.get_user_by_phone(db, phone=phone, role=role):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.PHONE_ALREADY_REGISTERED,
        )

    referred_by_id = None
    if payload.referral_code:
        referrer = customer_service.get_user_by_referral_code(
            db, payload.referral_code.strip().upper()
        )
        if not referrer:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=response.INVALID_REFERRAL_CODE,
            )
        referred_by_id = referrer.id

    first_name, last_name = split_full_name(
        payload.full_name, payload.first_name, payload.last_name
    )

    driver = User(
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        hashed_password=hash_password(payload.password),
        role=role,
        referral_code=customer_service.generate_unique_referral_code(db),
        referred_by=referred_by_id,
        license_number=payload.license_number.strip() if payload.license_number else None,
        is_verified=False,
        verification_status="pending",
    )
    db.add(driver)
    db.commit()
    db.refresh(driver)

    create_notification(
        db,
        user_id=driver.id,
        title="Driver Account Registered",
        message="Welcome to Rydr! Upload your documents to complete verification.",
        notification_type="verification",
        commit=True,
    )

    tokens = issue_token_pair(driver)
    return {
        "user": serialize_driver_profile(db, driver),
        **tokens,
    }


def login_driver(db: Session, payload: AuthLoginRequest) -> Dict[str, Any]:
    driver = authenticate_login(db, payload, required_role=UserRole.RIDER)
    return {
        "user": serialize_driver_profile(db, driver),
        **issue_token_pair(driver),
    }


def upload_driver_document(
    db: Session,
    *,
    driver: User,
    document_type_raw: str,
    file: UploadFile,
    document_number: Optional[str] = None,
    licence_number: Optional[str] = None,
    date_of_birth: Optional[date] = None,
    licence_expiry_date: Optional[date] = None,
) -> Dict[str, Any]:
    doc_type = parse_document_type(document_type_raw)
    file_url = upload_file(file, folder="documents", allowed_extensions=DOCUMENT_EXTENSIONS)

    doc = DriverDocument(
        driver_id=driver.id,
        document_type=int(doc_type),
        document_number=document_number.strip() if document_number else None,
        licence_number=(licence_number or driver.license_number or "").strip() or None,
        date_of_birth=date_of_birth,
        licence_document=file_url,
        licence_expiry_date=licence_expiry_date,
        verification_status=int(VerificationStatus.PENDING),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return serialize_driver_document(doc)


def update_driver_availability(
    db: Session, driver: User, is_online: bool
) -> Dict[str, bool]:
    if int(driver.role) == int(UserRole.RIDER) and not driver.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver account must be verified before going online",
        )
    driver.is_online = is_online
    db.commit()
    db.refresh(driver)
    return {"is_online": driver.is_online}


def get_driver_earnings(db: Session, driver: User) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_of_week = start_of_day - timedelta(days=start_of_day.weekday())
    start_of_month = start_of_day.replace(day=1)

    all_driver_bookings = list(
        db.scalars(
            select(Booking)
            .where(Booking.driver_id == driver.id)
            .order_by(Booking.id.desc())
        ).all()
    )

    completed = [b for b in all_driver_bookings if b.status == "completed"]
    total_earnings = 0.0
    today_earnings = 0.0
    weekly_earnings = 0.0
    monthly_earnings = 0.0

    recent_trips = []
    for b in completed:
        fare = float(b.final_fare or 0.0)
        total_earnings += fare
        ts = b.completed_at or b.updated_at or b.created_at
        if ts:
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            if ts >= start_of_day:
                today_earnings += fare
            if ts >= start_of_week:
                weekly_earnings += fare
            if ts >= start_of_month:
                monthly_earnings += fare
        if len(recent_trips) < 10:
            recent_trips.append(
                {
                    "booking_id": b.id,
                    "pickup_address": b.pickup_address,
                    "dropoff_address": b.dropoff_address,
                    "distance_km": b.distance_km,
                    "fare": round(fare, 2),
                    "completed_at": ts,
                }
            )

    return {
        "total_earnings": round(total_earnings, 2),
        "today_earnings": round(today_earnings, 2),
        "weekly_earnings": round(weekly_earnings, 2),
        "monthly_earnings": round(monthly_earnings, 2),
        "total_rides": len(all_driver_bookings),
        "completed_rides": len(completed),
        "wallet_balance": round(float(driver.wallet_balance or 0.0), 2),
        "currency": "INR",
        "recent_trips": recent_trips,
    }


def list_driver_bookings(
    db: Session,
    *,
    driver: User,
    status_filter: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    rejected_ids = set(
        db.scalars(
            select(BookingRejection.booking_id).where(
                BookingRejection.driver_id == driver.id
            )
        ).all()
    )

    s = status_filter.strip().lower() if status_filter and status_filter.strip() else None

    if s in ("pending", "searching"):
        condition = or_(
            Booking.driver_id == driver.id,
            Booking.driver_id.is_(None),
        )
        filters = [condition, Booking.status == s]
        if rejected_ids:
            filters.append(Booking.id.not_in(rejected_ids))
    elif s:
        filters = [Booking.driver_id == driver.id, Booking.status == s]
    else:
        open_available = (Booking.driver_id.is_(None)) & (
            Booking.status.in_(["pending", "searching"])
        )
        if rejected_ids:
            open_available = open_available & (Booking.id.not_in(rejected_ids))
        filters = [or_(Booking.driver_id == driver.id, open_available)]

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
        "results": [serialize_booking(b, viewer=driver) for b in items],
        "count": total,
    }


def update_driver_location(
    db: Session, driver: User, payload: DriverLocationUpdateRequest
) -> Dict[str, Any]:
    """Store the latest driver coordinates and record in log history."""
    validate_coordinates(payload.latitude, payload.longitude)

    now = datetime.now(timezone.utc)
    driver.current_latitude = payload.latitude
    driver.current_longitude = payload.longitude
    driver.last_location_updated_at = now
    if driver.is_verified or int(driver.role) == int(UserRole.ADMIN):
        driver.is_online = True

    log_entry = DriverLocationLog(
        driver_id=driver.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        recorded_at=now,
    )
    db.add(log_entry)

    db.commit()
    db.refresh(driver)

    return {
        "message": "Driver location updated successfully",
        "driver_id": driver.id,
        "latitude": driver.current_latitude,
        "longitude": driver.current_longitude,
        "last_updated": driver.last_location_updated_at,
    }


def find_nearby_drivers(
    db: Session,
    latitude: float,
    longitude: float,
    radius_km: float = 5.0,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Find nearby online drivers within radius_km using indexed bounding box and Haversine formula."""
    validate_coordinates(latitude, longitude)

    lat_delta = radius_km / 111.0
    lon_delta = radius_km / (111.0 * max(0.01, math.cos(math.radians(latitude))))

    min_lat, max_lat = latitude - lat_delta, latitude + lat_delta
    min_lon, max_lon = longitude - lon_delta, longitude + lon_delta

    stmt = select(User).where(
        User.role == int(UserRole.RIDER),
        User.is_active.is_(True),
        User.is_online.is_(True),
        User.current_latitude.is_not(None),
        User.current_longitude.is_not(None),
        User.current_latitude.between(min_lat, max_lat),
        User.current_longitude.between(min_lon, max_lon),
    )

    candidates = db.scalars(stmt).all()

    nearby_list = []
    for d in candidates:
        dist = haversine_distance_km(
            latitude, longitude, d.current_latitude, d.current_longitude
        )
        if dist <= radius_km:
            nearby_list.append(
                {
                    "id": d.id,
                    "name": d.full_name or f"{d.first_name} {d.last_name}",
                    "latitude": d.current_latitude,
                    "longitude": d.current_longitude,
                    "distance_km": dist,
                    "rating": d.rating,
                    "vehicle_model": d.vehicle_model or "Standard Cab",
                    "vehicle_plate": d.vehicle_plate or "Available",
                    "is_online": d.is_online,
                    "last_updated": d.last_location_updated_at,
                }
            )

    nearby_list.sort(key=lambda x: x["distance_km"])
    return nearby_list[:limit]
