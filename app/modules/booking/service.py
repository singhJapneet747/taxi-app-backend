import json
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.booking_rejection import BookingRejection
from app.models.coupon import Coupon
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle
from app.models.vehicle_category import VehicleCategory
from app.modules.booking.schema import (
    BookingCreateRequest,
    FareEstimateRequest,
)
from app.services.geo_utils import (
    estimate_road_distance_and_duration,
    haversine_distance_km,
    validate_coordinates,
)
from app.services.notifications import create_notification
from app.services.routing import routing_service

_CATEGORY_SLUG_ALIASES = {
    "cat-moto": "bike",
    "rydrmoto": "bike",
    "moto": "bike",
    "cat-auto": "auto rickshaw",
    "rydrauto": "auto rickshaw",
    "auto": "auto rickshaw",
    "cat-go": "hatchback",
    "rydrgo": "hatchback",
    "go": "hatchback",
    "cat-ev": "scooter",
    "rydrev": "scooter",
    "ev": "scooter",
    "cat-prime": "sedan",
    "rydrprime": "sedan",
    "prime": "sedan",
    "cat-xl": "suv",
    "rydrxl": "suv",
    "xl": "suv",
    "cat-premier": "sedan",
    "rydrpremier": "sedan",
    "premier": "sedan",
}

ALLOWED_BOOKING_TRANSITIONS = {
    "pending": {"searching", "accepted", "driver_assigned", "cancelled"},
    "searching": {"accepted", "driver_assigned", "cancelled"},
    "accepted": {"driver_assigned", "arrived", "in_progress", "cancelled"},
    "driver_assigned": {"accepted", "arrived", "in_progress", "cancelled"},
    "arrived": {"in_progress", "cancelled"},
    "in_progress": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


def _generate_ride_otp() -> str:
    return f"{secrets.randbelow(9000) + 1000}"


def serialize_booking(booking: Booking, viewer: Optional[User] = None) -> Dict[str, Any]:
    """Serialize a Booking ORM object, hiding OTP from unauthorized/driver viewers."""
    can_view_otp = False
    if viewer is not None:
        if int(viewer.role) == int(UserRole.ADMIN) or booking.customer_id == viewer.id:
            can_view_otp = True

    cat_name = booking.vehicle_category.category_name if booking.vehicle_category else None
    return {
        "id": booking.id,
        "customer_id": booking.customer_id,
        "driver_id": booking.driver_id,
        "vehicle_category_id": booking.vehicle_category_id,
        "vehicle_category_name": cat_name,
        "assigned_vehicle_id": booking.assigned_vehicle_id,
        "pickup_address": booking.pickup_address,
        "pickup_latitude": booking.pickup_latitude,
        "pickup_longitude": booking.pickup_longitude,
        "dropoff_address": booking.dropoff_address,
        "dropoff_latitude": booking.dropoff_latitude,
        "dropoff_longitude": booking.dropoff_longitude,
        "distance_km": booking.distance_km,
        "duration_minutes": booking.duration_minutes,
        "base_fare": booking.base_fare,
        "additional_charges": booking.additional_charges,
        "discount": booking.discount,
        "final_fare": booking.final_fare,
        "estimated_fare": booking.final_fare,
        "coupon_code": booking.coupon_code,
        "status": booking.status,
        "otp": booking.otp if can_view_otp else None,
        "payment_status": booking.payment_status,
        "cancellation_reason": booking.cancellation_reason,
        "created_at": booking.created_at,
        "updated_at": booking.updated_at,
    }


def get_vehicle_category(db: Session, category_id: Union[int, str]) -> VehicleCategory:
    """Resolve a VehicleCategory by numeric ID, slug, category_name, or Rydr alias."""
    category: Optional[VehicleCategory] = None

    if isinstance(category_id, int) or (isinstance(category_id, str) and category_id.strip().isdigit()):
        cat = db.get(VehicleCategory, int(str(category_id).strip()))
        if cat and cat.is_active:
            category = cat
    elif isinstance(category_id, str) and category_id.strip():
        key = category_id.strip().lower()
        category = db.execute(
            select(VehicleCategory).where(
                VehicleCategory.is_active.is_(True),
                or_(
                    func.lower(VehicleCategory.slug) == key,
                    func.lower(VehicleCategory.category_name) == key,
                ),
            )
        ).scalar_one_or_none()

        if not category and key in _CATEGORY_SLUG_ALIASES:
            alias_name = _CATEGORY_SLUG_ALIASES[key]
            category = db.execute(
                select(VehicleCategory).where(
                    VehicleCategory.is_active.is_(True),
                    func.lower(VehicleCategory.category_name) == alias_name,
                )
            ).scalar_one_or_none()

    if not category:
        category = db.execute(
            select(VehicleCategory).where(VehicleCategory.is_active.is_(True))
        ).scalars().first()
        if not category:
            category = VehicleCategory(
                id=1,
                vehicle_type=1,
                category_name="Standard",
                base_fare=50.0,
                per_km_rate=12.0,
                per_minute_rate=1.5,
                minimum_fare=80.0,
                seating_capacity=4,
            )
    return category


def _find_valid_coupon(
    db: Session, coupon_code: Optional[str], subtotal: float
) -> Tuple[Optional[Coupon], float, Optional[str]]:
    if not coupon_code or not coupon_code.strip():
        return None, 0.0, None

    code = coupon_code.strip().upper()
    coupon = db.execute(
        select(Coupon).where(Coupon.code == code, Coupon.is_active.is_(True))
    ).scalar_one_or_none()

    if not coupon:
        return None, 0.0, None

    if coupon.expires_at:
        exp = coupon.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            return None, 0.0, None

    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        return None, 0.0, None

    if subtotal < coupon.min_order_amount:
        return None, 0.0, None

    discount = 0.0
    if coupon.discount_percentage > 0:
        calculated = round(subtotal * (coupon.discount_percentage / 100.0), 2)
        discount = min(calculated, coupon.max_discount if coupon.max_discount > 0 else calculated)
    elif coupon.flat_discount > 0:
        discount = min(coupon.flat_discount, subtotal)

    return coupon, round(discount, 2), code


def apply_coupon_discount(
    db: Session, coupon_code: Optional[str], subtotal: float
) -> Tuple[float, Optional[str]]:
    _, discount, code = _find_valid_coupon(db, coupon_code, subtotal)
    return discount, code


async def estimate_fare(
    db: Session, payload: FareEstimateRequest
) -> Dict[str, Any]:
    """Calculate journey distance, duration, and full fare breakdown."""
    validate_coordinates(payload.pickup_latitude, payload.pickup_longitude, "pickup")
    validate_coordinates(payload.dropoff_latitude, payload.dropoff_longitude, "dropoff")

    route = await routing_service.calculate_route(
        payload.pickup_latitude,
        payload.pickup_longitude,
        payload.dropoff_latitude,
        payload.dropoff_longitude,
    )

    category = get_vehicle_category(db, payload.vehicle_category_id)

    dist_km = route["distance_km"]
    dur_minutes = route["duration_minutes"]

    base_fare = round(category.base_fare, 2)
    dist_fare = round(dist_km * category.per_km_rate, 2)
    time_fare = round(dur_minutes * category.per_minute_rate, 2)

    subtotal = round(base_fare + dist_fare + time_fare, 2)
    additional_charges = round(subtotal * 0.05, 2)
    gross_fare = max(category.minimum_fare, round(subtotal + additional_charges, 2))

    discount, applied_code = apply_coupon_discount(db, payload.coupon_code, gross_fare)
    final_fare = max(0.0, round(gross_fare - discount, 2))

    return {
        "distance_km": dist_km,
        "duration_minutes": dur_minutes,
        "distance_meters": route["distance_meters"],
        "duration_seconds": route["duration_seconds"],
        "base_fare": base_fare,
        "distance_fare": dist_fare,
        "time_fare": time_fare,
        "additional_charges": additional_charges,
        "discount": discount,
        "final_fare": final_fare,
        "estimated_fare": final_fare,
        "currency": "INR",
        "vehicle_category": {
            "id": category.id,
            "name": category.category_name,
            "capacity": category.seating_capacity,
        },
        "coupon_applied": applied_code,
    }


def find_nearest_available_driver(
    db: Session,
    pickup_lat: float,
    pickup_lon: float,
    max_radius_km: float = 10.0,
    exclude_driver_ids: Optional[set[int]] = None,
    category_id: Optional[int] = None,
) -> Optional[User]:
    """Find the closest eligible rider with an active, approved matching vehicle."""
    excluded = exclude_driver_ids or set()
    query = (
        select(User, Vehicle)
        .join(Vehicle, Vehicle.driver_id == User.id)
        .where(
            User.role == int(UserRole.RIDER),
            User.is_active.is_(True),
            User.is_verified.is_(True),
            User.is_online.is_(True),
            Vehicle.is_active.is_(True),
            Vehicle.verification_status == "approved",
            User.current_latitude.is_not(None),
            User.current_longitude.is_not(None),
        )
    )
    if category_id is not None:
        category = db.get(VehicleCategory, category_id)
        if category:
            query = query.where(Vehicle.vehicle_type == category.vehicle_type)
    if excluded:
        query = query.where(User.id.not_in(excluded))

    matches = db.execute(query).all()
    if not matches:
        # Preserve legacy behavior for deployments that predate rider vehicle records.
        vehicle_count = db.scalar(select(func.count(Vehicle.id))) or 0
        if vehicle_count:
            return None
        drivers = db.execute(
            select(User).where(
                User.role == int(UserRole.RIDER),
                User.is_active.is_(True),
                User.is_verified.is_(True),
                User.is_online.is_(True),
                User.current_latitude.is_not(None),
                User.current_longitude.is_not(None),
            )
        ).scalars().all()
        matches = [(driver, None) for driver in drivers if driver.id not in excluded]

    nearest_driver = None
    min_dist = float("inf")
    for d, _vehicle in matches:
        dist = haversine_distance_km(
            pickup_lat, pickup_lon, d.current_latitude, d.current_longitude
        )
        if dist <= max_radius_km and dist < min_dist:
            min_dist = dist
            nearest_driver = d

    return nearest_driver


def find_eligible_driver_vehicles(
    db: Session,
    *,
    category_id: int,
    exclude_driver_ids: Optional[set[int]] = None,
) -> list[Vehicle]:
    """Return active, approved vehicles that match a booking category."""
    category = db.get(VehicleCategory, category_id)
    if not category:
        return []
    query = (
        select(Vehicle)
        .join(User, Vehicle.driver_id == User.id)
        .where(
            User.role == int(UserRole.RIDER),
            User.is_active.is_(True),
            User.is_verified.is_(True),
            User.is_online.is_(True),
            Vehicle.is_active.is_(True),
            Vehicle.verification_status == "approved",
            Vehicle.category_id == category.id,
            Vehicle.vehicle_type == category.vehicle_type,
        )
    )
    if exclude_driver_ids:
        query = query.where(Vehicle.driver_id.not_in(exclude_driver_ids))
    return list(db.scalars(query).all())


async def create_booking(
    db: Session, customer: User, payload: BookingCreateRequest
) -> Dict[str, Any]:
    """Create a new booking with validated coordinates, calculated route, and fare."""
    validate_coordinates(payload.pickup_latitude, payload.pickup_longitude, "pickup")
    validate_coordinates(payload.dropoff_latitude, payload.dropoff_longitude, "dropoff")

    category = get_vehicle_category(db, payload.vehicle_category_id)
    estimate = await estimate_fare(
        db,
        FareEstimateRequest(
            pickup_latitude=payload.pickup_latitude,
            pickup_longitude=payload.pickup_longitude,
            dropoff_latitude=payload.dropoff_latitude,
            dropoff_longitude=payload.dropoff_longitude,
            vehicle_category_id=category.id,
            coupon_code=payload.coupon_code,
        ),
    )

    route = await routing_service.calculate_route(
        payload.pickup_latitude,
        payload.pickup_longitude,
        payload.dropoff_latitude,
        payload.dropoff_longitude,
    )

    eligible_vehicles = find_eligible_driver_vehicles(db, category_id=category.id)

    # Ensure FK exists when DB has seeded categories; if fallback in-memory id wasn't persisted, use None
    db_category_id = category.id if db.get(VehicleCategory, category.id) else None

    booking = Booking(
        customer_id=customer.id,
        vehicle_category_id=db_category_id,
        pickup_address=payload.pickup_address.strip(),
        pickup_latitude=payload.pickup_latitude,
        pickup_longitude=payload.pickup_longitude,
        dropoff_address=payload.dropoff_address.strip(),
        dropoff_latitude=payload.dropoff_latitude,
        dropoff_longitude=payload.dropoff_longitude,
        distance_km=estimate["distance_km"],
        duration_minutes=estimate["duration_minutes"],
        base_fare=estimate["base_fare"],
        additional_charges=estimate["additional_charges"],
        discount=estimate["discount"],
        final_fare=estimate["final_fare"],
        coupon_code=estimate["coupon_applied"],
        status="searching",
        route_polyline=json.dumps(route["polyline"]),
    )

    db.add(booking)

    if estimate["coupon_applied"]:
        coupon = db.execute(
            select(Coupon).where(Coupon.code == estimate["coupon_applied"])
        ).scalar_one_or_none()
        if coupon:
            coupon.used_count += 1

    db.flush()

    create_notification(
        db,
        user_id=customer.id,
        title="Booking Created",
        message=f"Booking #{booking.id} created. Searching for available riders.",
        notification_type="booking",
        reference_id=booking.id,
    )
    notified_rider_ids: set[int] = set()
    for vehicle in eligible_vehicles:
        if vehicle.driver_id in notified_rider_ids:
            continue
        notified_rider_ids.add(vehicle.driver_id)
        create_notification(
            db,
            user_id=vehicle.driver_id,
            title="New Ride Request",
            message=(
                f"Ride #{booking.id} needs a {category.category_name} "
                f"from {booking.pickup_address} to {booking.dropoff_address}. "
                f"Estimated fare: {booking.final_fare:.2f} INR."
            ),
            notification_type="ride_request",
            reference_id=booking.id,
        )
    db.commit()
    db.refresh(booking)
    return serialize_booking(booking, viewer=customer)


def list_bookings(
    db: Session,
    *,
    current_user: User,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    """List bookings scoped by the authenticated user's role."""
    filters = []
    role = int(current_user.role)

    if role == int(UserRole.CUSTOMER):
        filters.append(Booking.customer_id == current_user.id)
    elif role == int(UserRole.RIDER):
        filters.append(Booking.driver_id == current_user.id)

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
    bookings = list(
        db.scalars(
            select(Booking)
            .where(*filters)
            .order_by(Booking.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {
        "results": [serialize_booking(b, viewer=current_user) for b in bookings],
        "count": total,
    }


def _get_booking_or_404(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    return booking


def get_booking_detail(
    db: Session, booking_id: int, current_user: User
) -> Dict[str, Any]:
    booking = _get_booking_or_404(db, booking_id)
    role = int(current_user.role)
    is_owner = booking.customer_id == current_user.id
    is_assigned_driver = booking.driver_id == current_user.id
    is_admin = role == int(UserRole.ADMIN)
    is_open_for_driver = (
        role == int(UserRole.RIDER)
        and booking.driver_id is None
        and booking.status in ("pending", "searching")
    )

    if not (is_owner or is_assigned_driver or is_admin or is_open_for_driver):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this booking",
        )
    return serialize_booking(booking, viewer=current_user)


def cancel_booking(
    db: Session,
    *,
    booking_id: int,
    current_user: User,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    booking = _get_booking_or_404(db, booking_id)
    role = int(current_user.role)
    is_owner = booking.customer_id == current_user.id
    is_assigned_driver = booking.driver_id == current_user.id
    is_admin = role == int(UserRole.ADMIN)

    if not (is_owner or is_assigned_driver or is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to cancel this booking",
        )

    if booking.status in ("completed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a booking that is already '{booking.status}'",
        )

    if booking.status == "in_progress" and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot cancel a ride that is already in progress",
        )

    booking.status = "cancelled"
    booking.cancellation_reason = reason.strip() if reason else None
    booking.cancelled_by = current_user.id
    booking.cancelled_at = datetime.now(timezone.utc)

    if booking.customer_id != current_user.id:
        create_notification(
            db,
            user_id=booking.customer_id,
            title="Booking Cancelled",
            message=f"Booking #{booking.id} was cancelled.",
            notification_type="booking",
            reference_id=booking.id,
        )
    if booking.driver_id and booking.driver_id != current_user.id:
        create_notification(
            db,
            user_id=booking.driver_id,
            title="Booking Cancelled",
            message=f"Booking #{booking.id} was cancelled by the customer.",
            notification_type="booking",
            reference_id=booking.id,
        )

    db.commit()
    db.refresh(booking)
    return serialize_booking(booking, viewer=current_user)


def accept_booking(
    db: Session,
    *,
    booking_id: int,
    current_driver: User,
) -> Dict[str, Any]:
    if int(current_driver.role) != int(UserRole.RIDER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only riders can accept ride requests",
        )
    if int(current_driver.role) == int(UserRole.RIDER) and not current_driver.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver account must be verified before accepting rides",
        )
    if not current_driver.is_online:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Rider must be online to accept ride requests",
        )

    booking = db.execute(
        select(Booking).where(Booking.id == booking_id).with_for_update()
    ).scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    existing_rejection = db.scalar(
        select(BookingRejection.id).where(
            BookingRejection.booking_id == booking.id,
            BookingRejection.driver_id == current_driver.id,
        )
    )
    if existing_rejection is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have rejected this ride request",
        )

    if booking.status in ("completed", "cancelled", "in_progress", "arrived"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot accept booking in status '{booking.status}'",
        )

    if booking.driver_id is not None and booking.driver_id != current_driver.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sorry, this ride has already been accepted by another rider.",
        )
    if booking.status not in ("pending", "searching", "driver_assigned", "accepted"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sorry, this ride has already been accepted by another rider.",
        )
    if booking.status == "accepted" and booking.driver_id == current_driver.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This ride has already been accepted",
        )

    category = db.get(VehicleCategory, booking.vehicle_category_id) if booking.vehicle_category_id else None
    matching_vehicle = None
    if category:
        matching_vehicle = db.execute(
            select(Vehicle).where(
                Vehicle.driver_id == current_driver.id,
                Vehicle.category_id == category.id,
                Vehicle.vehicle_type == category.vehicle_type,
                Vehicle.is_active.is_(True),
                Vehicle.verification_status == "approved",
            ).order_by(Vehicle.id.asc())
        ).scalar_one_or_none()
        if not matching_vehicle:
            vehicle_count = db.scalar(select(func.count(Vehicle.id))) or 0
            if vehicle_count:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="No active, approved vehicle matches this ride category",
                )

    now = datetime.now(timezone.utc)
    booking.driver_id = current_driver.id
    if matching_vehicle:
        booking.assigned_vehicle_id = matching_vehicle.id
    booking.status = "accepted"
    booking.accepted_at = booking.accepted_at or now
    if not booking.otp:
        booking.otp = _generate_ride_otp()

    create_notification(
        db,
        user_id=booking.customer_id,
        title="Driver Accepted Your Ride",
        message=f"{current_driver.full_name} accepted booking #{booking.id}. Your ride OTP is {booking.otp}.",
        notification_type="booking",
        reference_id=booking.id,
    )
    if booking.vehicle_category_id:
        eligible = find_eligible_driver_vehicles(
            db,
            category_id=booking.vehicle_category_id,
            exclude_driver_ids={current_driver.id},
        )
        rejected_ids = set(
            db.scalars(
                select(BookingRejection.driver_id).where(
                    BookingRejection.booking_id == booking.id
                )
            ).all()
        )
        for vehicle in eligible:
            if vehicle.driver_id in rejected_ids:
                continue
            create_notification(
                db,
                user_id=vehicle.driver_id,
                title="Ride Request Unavailable",
                message=f"Ride #{booking.id} has already been accepted by another rider.",
                notification_type="ride_request",
                reference_id=booking.id,
            )

    db.commit()
    db.refresh(booking)
    return serialize_booking(booking, viewer=current_driver)


def reject_booking(
    db: Session,
    *,
    booking_id: int,
    current_driver: User,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    booking = _get_booking_or_404(db, booking_id)

    if booking.status in ("in_progress", "completed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reject booking in status '{booking.status}'",
        )

    if booking.driver_id is not None and booking.driver_id != current_driver.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Booking is assigned to a different driver",
        )

    existing_rej = db.execute(
        select(BookingRejection).where(
            BookingRejection.booking_id == booking.id,
            BookingRejection.driver_id == current_driver.id,
        )
    ).scalar_one_or_none()
    if not existing_rej:
        db.add(
            BookingRejection(
                booking_id=booking.id,
                driver_id=current_driver.id,
                reason=reason.strip() if reason else None,
            )
        )
    db.flush()

    if booking.driver_id == current_driver.id:
        rejected_driver_ids = set(
            db.scalars(
                select(BookingRejection.driver_id).where(
                    BookingRejection.booking_id == booking.id
                )
            ).all()
        )
        next_driver = find_nearest_available_driver(
            db,
            booking.pickup_latitude,
            booking.pickup_longitude,
            exclude_driver_ids=rejected_driver_ids,
            category_id=booking.vehicle_category_id,
        )
        if next_driver:
            booking.driver_id = next_driver.id
            booking.status = "driver_assigned"
            booking.otp = _generate_ride_otp()
            create_notification(
                db,
                user_id=next_driver.id,
                title="New Ride Assigned",
                message=f"You have been assigned to ride #{booking.id}.",
                notification_type="booking",
                reference_id=booking.id,
            )
        else:
            booking.driver_id = None
            booking.otp = None
            booking.status = "searching"

    db.commit()
    db.refresh(booking)
    return serialize_booking(booking, viewer=current_driver)


def update_booking_status(
    db: Session,
    *,
    booking_id: int,
    current_user: User,
    new_status: str,
    otp: Optional[str] = None,
) -> Dict[str, Any]:
    booking = _get_booking_or_404(db, booking_id)
    is_admin = int(current_user.role) == int(UserRole.ADMIN)
    is_assigned_driver = booking.driver_id == current_user.id

    if not (is_admin or is_assigned_driver):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned driver or an admin can update ride status",
        )

    target = new_status.strip().lower()
    allowed = ALLOWED_BOOKING_TRANSITIONS.get(booking.status, set())
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from '{booking.status}' to '{target}'",
        )

    now = datetime.now(timezone.utc)

    if target in ("accepted", "driver_assigned") and not booking.otp:
        booking.otp = _generate_ride_otp()

    if target == "accepted":
        booking.accepted_at = booking.accepted_at or now
    elif target == "arrived":
        booking.arrived_at = now
        create_notification(
            db,
            user_id=booking.customer_id,
            title="Driver Has Arrived",
            message=f"Your driver has arrived at pickup for booking #{booking.id}. Share OTP {booking.otp} to start the ride.",
            notification_type="booking",
            reference_id=booking.id,
        )
    elif target == "in_progress":
        if not booking.otp:
            booking.otp = _generate_ride_otp()
        if not otp or otp.strip() != booking.otp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or missing 4-digit ride OTP",
            )
        booking.started_at = now
        create_notification(
            db,
            user_id=booking.customer_id,
            title="Ride Started",
            message=f"Your ride #{booking.id} is now in progress.",
            notification_type="booking",
            reference_id=booking.id,
        )
    elif target == "completed":
        booking.completed_at = now
        create_notification(
            db,
            user_id=booking.customer_id,
            title="Ride Completed",
            message=f"Ride #{booking.id} completed. Total fare: {booking.final_fare:.2f} INR.",
            notification_type="booking",
            reference_id=booking.id,
        )

    booking.status = target
    db.commit()
    db.refresh(booking)
    return serialize_booking(booking, viewer=current_user)


def get_booking_tracking(
    db: Session, booking_id: int, current_user: User
) -> Dict[str, Any]:
    """Retrieve tracking details with authorization and real-time ETA calculation."""
    booking = _get_booking_or_404(db, booking_id)

    is_owner = booking.customer_id == current_user.id
    is_assigned_driver = booking.driver_id == current_user.id
    is_admin = int(current_user.role) == int(UserRole.ADMIN)

    if not (is_owner or is_assigned_driver or is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to track this booking",
        )

    polyline = None
    if booking.route_polyline:
        try:
            polyline = json.loads(booking.route_polyline)
        except Exception:
            polyline = None

    driver_data = None
    driver_lat = None
    driver_lon = None
    eta_minutes = None

    if booking.driver_id:
        driver = db.get(User, booking.driver_id)
        if driver:
            driver_lat = driver.current_latitude
            driver_lon = driver.current_longitude
            driver_data = {
                "id": driver.id,
                "name": driver.full_name or f"{driver.first_name} {driver.last_name}",
                "phone": driver.phone,
                "latitude": driver.current_latitude,
                "longitude": driver.current_longitude,
                "last_updated": driver.last_location_updated_at,
                "rating": driver.rating,
                "vehicle_model": driver.vehicle_model,
                "vehicle_plate": driver.vehicle_plate,
            }

            if driver.current_latitude is not None and driver.current_longitude is not None:
                target_lat = (
                    booking.pickup_latitude
                    if booking.status in ["driver_assigned", "pending", "searching", "accepted"]
                    else booking.dropoff_latitude
                )
                target_lon = (
                    booking.pickup_longitude
                    if booking.status in ["driver_assigned", "pending", "searching", "accepted"]
                    else booking.dropoff_longitude
                )
                _, eta, _, _ = estimate_road_distance_and_duration(
                    driver.current_latitude,
                    driver.current_longitude,
                    target_lat,
                    target_lon,
                )
                eta_minutes = eta
            else:
                eta_minutes = booking.duration_minutes

    return {
        "booking": {
            "id": booking.id,
            "status": booking.status,
            "pickup_latitude": booking.pickup_latitude,
            "pickup_longitude": booking.pickup_longitude,
            "dropoff_latitude": booking.dropoff_latitude,
            "dropoff_longitude": booking.dropoff_longitude,
            "pickup_address": booking.pickup_address,
            "dropoff_address": booking.dropoff_address,
            "route_polyline": polyline,
        },
        "driver": driver_data,
        "driver_latitude": driver_lat,
        "driver_longitude": driver_lon,
        "eta_minutes": eta_minutes,
    }
