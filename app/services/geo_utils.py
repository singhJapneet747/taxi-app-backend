import math
from typing import List, Tuple
from fastapi import HTTPException, status


def validate_coordinates(latitude: float, longitude: float, field_prefix: str = "") -> None:
    """Validate latitude (-90 to 90) and longitude (-180 to 180)."""
    prefix = f"{field_prefix} " if field_prefix else ""
    if not isinstance(latitude, (int, float)) or math.isnan(latitude) or math.isinf(latitude):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{prefix}latitude must be a valid finite number",
        )
    if not isinstance(longitude, (int, float)) or math.isnan(longitude) or math.isinf(longitude):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{prefix}longitude must be a valid finite number",
        )
    if latitude < -90.0 or latitude > 90.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{prefix}latitude must be between -90 and 90 degrees",
        )
    if longitude < -180.0 or longitude > 180.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{prefix}longitude must be between -180 and 180 degrees",
        )


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points on the Earth (in km)."""
    R = 6371.0  # Earth radius in kilometers

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    return round(R * c, 3)


def estimate_road_distance_and_duration(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> Tuple[float, int, int, int]:
    """Fallback road estimator using typical urban circuity factor (1.3x) and 25-30 km/h average speed.
    Returns: (distance_km, duration_minutes, distance_meters, duration_seconds)
    """
    straight_km = haversine_distance_km(lat1, lon1, lat2, lon2)
    # Urban circuity factor ~ 1.3
    road_km = max(0.5, round(straight_km * 1.3, 1))
    distance_meters = int(road_km * 1000)
    # Average urban speed 25 km/h -> duration_hours = road_km / 25
    duration_minutes = max(1, int(round((road_km / 25.0) * 60.0)))
    duration_seconds = duration_minutes * 60
    return road_km, duration_minutes, distance_meters, duration_seconds


def generate_interpolated_polyline(
    lat1: float, lon1: float, lat2: float, lon2: float, num_points: int = 5
) -> List[List[float]]:
    """Generate realistic interpolated Leaflet coordinate pairs [latitude, longitude]."""
    points: List[List[float]] = []
    # Add slight natural curvature
    mid_lat = (lat1 + lat2) / 2.0 + (lon2 - lon1) * 0.05
    mid_lon = (lon1 + lon2) / 2.0 - (lat2 - lat1) * 0.05

    for i in range(num_points):
        t = i / (num_points - 1)
        # Quadratic bezier interpolation
        lat = (1 - t) ** 2 * lat1 + 2 * (1 - t) * t * mid_lat + t**2 * lat2
        lon = (1 - t) ** 2 * lon1 + 2 * (1 - t) * t * mid_lon + t**2 * lon2
        points.append([round(lat, 6), round(lon, 6)])

    return points
