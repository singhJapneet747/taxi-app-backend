import math
from datetime import datetime, timezone
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.driver_location import DriverLocationLog
from app.models.user import User, UserRole
from app.modules.driver.schema import DriverLocationUpdateRequest
from app.services.geo_utils import haversine_distance_km, validate_coordinates


def update_driver_location(
    db: Session, driver: User, payload: DriverLocationUpdateRequest
) -> Dict[str, Any]:
    """Store the latest driver coordinates and record in log history."""
    validate_coordinates(payload.latitude, payload.longitude)

    now = datetime.now(timezone.utc)
    driver.current_latitude = payload.latitude
    driver.current_longitude = payload.longitude
    driver.last_location_updated_at = now
    driver.is_online = True

    # Audit log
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

    # Bounding box optimization for indexing
    lat_delta = radius_km / 111.0
    lon_delta = radius_km / (111.0 * max(0.01, math.cos(math.radians(latitude))))

    min_lat, max_lat = latitude - lat_delta, latitude + lat_delta
    min_lon, max_lon = longitude - lon_delta, longitude + lon_delta

    stmt = select(User).where(
        User.role == int(UserRole.RIDER),
        User.is_active == True,
        User.is_online == True,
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

    # Sort by nearest first
    nearby_list.sort(key=lambda x: x["distance_km"])
    return nearby_list[:limit]
