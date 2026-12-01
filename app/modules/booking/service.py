import json
from datetime import datetime
from typing import Any, Dict, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.coupon import Coupon
from app.models.user import User, UserRole
from app.models.vehicle_category import VehicleCategory
from app.modules.booking.schema import (
    BookingCreateRequest,
    FareEstimateRequest,
    FareEstimateResponse,
    VehicleCategoryBrief,
)
from app.services.geo_utils import (
    estimate_road_distance_and_duration,
    haversine_distance_km,
    validate_coordinates,
)
from app.services.routing import routing_service


def get_vehicle_category(db: Session, category_id: int) -> VehicleCategory:
    category = db.get(VehicleCategory, category_id)
    if not category or not category.is_active:
        # Fallback to category 1 or first active category
        category = db.execute(
            select(VehicleCategory).where(VehicleCategory.is_active == True)
        ).scalars().first()
        if not category:
            # Create a default in-memory fallback if none exists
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


def apply_coupon_discount(
    db: Session, coupon_code: Optional[str], subtotal: float
) -> Tuple[float, Optional[str]]:
    if not coupon_code or not coupon_code.strip():
        return 0.0, None

    code = coupon_code.strip().upper()
    coupon = db.execute(
        select(Coupon).where(Coupon.code == code, Coupon.is_active == True)
    ).scalar_one_or_none()

    if not coupon:
        return 0.0, None

    if coupon.expires_at and coupon.expires_at < datetime.now(coupon.expires_at.tzinfo):
        return 0.0, None

    if subtotal < coupon.min_order_amount:
        return 0.0, None

    discount = 0.0
    if coupon.discount_percentage > 0:
        calculated = round(subtotal * (coupon.discount_percentage / 100.0), 2)
        discount = min(calculated, coupon.max_discount if coupon.max_discount > 0 else calculated)
    elif coupon.flat_discount > 0:
        discount = min(coupon.flat_discount, subtotal)

    return round(discount, 2), code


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

    # Taxes / service charge (~5% of fare)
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
        "currency": "INR",
        "vehicle_category": {
            "id": category.id,
            "name": category.category_name,
            "capacity": category.seating_capacity,
        },
        "coupon_applied": applied_code,
    }


def find_nearest_available_driver(
    db: Session, pickup_lat: float, pickup_lon: float, max_radius_km: float = 10.0
) -> Optional[User]:
    """Find the closest active, online driver to the pickup location."""
    drivers = db.execute(
        select(User).where(
            User.role == int(UserRole.RIDER),
            User.is_active == True,
            User.is_online == True,
            User.current_latitude.is_not(None),
            User.current_longitude.is_not(None),
        )
    ).scalars().all()

    nearest_driver = None
    min_dist = float("inf")

    for d in drivers:
        dist = haversine_distance_km(
            pickup_lat, pickup_lon, d.current_latitude, d.current_longitude
        )
        if dist <= max_radius_km and dist < min_dist:
            min_dist = dist
            nearest_driver = d

    return nearest_driver


async def create_booking(
    db: Session, customer: User, payload: BookingCreateRequest
) -> Booking:
    """Create a new booking with validated coordinates, calculated route, and fare."""
    validate_coordinates(payload.pickup_latitude, payload.pickup_longitude, "pickup")
    validate_coordinates(payload.dropoff_latitude, payload.dropoff_longitude, "dropoff")

    estimate = await estimate_fare(
        db,
        FareEstimateRequest(
            pickup_latitude=payload.pickup_latitude,
            pickup_longitude=payload.pickup_longitude,
            dropoff_latitude=payload.dropoff_latitude,
            dropoff_longitude=payload.dropoff_longitude,
            vehicle_category_id=payload.vehicle_category_id,
            coupon_code=payload.coupon_code,
        ),
    )

    # Fetch polyline route
    route = await routing_service.calculate_route(
        payload.pickup_latitude,
        payload.pickup_longitude,
        payload.dropoff_latitude,
        payload.dropoff_longitude,
    )

    # Check for nearest driver
    assigned_driver = find_nearest_available_driver(
        db, payload.pickup_latitude, payload.pickup_longitude
    )

    booking = Booking(
        customer_id=customer.id,
        driver_id=assigned_driver.id if assigned_driver else None,
        vehicle_category_id=payload.vehicle_category_id,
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
        status="driver_assigned" if assigned_driver else "pending",
        route_polyline=json.dumps(route["polyline"]),
    )

    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def get_booking_tracking(
    db: Session, booking_id: int, current_user: User
) -> Dict[str, Any]:
    """Retrieve tracking details with authorization and real-time ETA calculation."""
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )

    # Authorization: Customer who owns it, assigned Driver, or Admin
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
    eta_minutes = None

    if booking.driver_id:
        driver = db.get(User, booking.driver_id)
        if driver:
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

            # Calculate ETA if coordinates available
            if driver.current_latitude and driver.current_longitude:
                target_lat = booking.pickup_latitude if booking.status in ["driver_assigned", "pending"] else booking.dropoff_latitude
                target_lon = booking.pickup_longitude if booking.status in ["driver_assigned", "pending"] else booking.dropoff_longitude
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
        "eta_minutes": eta_minutes,
    }

