from typing import List
from pydantic import BaseModel, Field


class RouteCalculationRequest(BaseModel):
    pickup_latitude: float = Field(..., ge=-90.0, le=90.0)
    pickup_longitude: float = Field(..., ge=-180.0, le=180.0)
    dropoff_latitude: float = Field(..., ge=-90.0, le=90.0)
    dropoff_longitude: float = Field(..., ge=-180.0, le=180.0)


class RouteCalculationResponse(BaseModel):
    distance_km: float
    duration_minutes: int
    distance_meters: int
    duration_seconds: int
    polyline: List[List[float]]
    provider: str


class AlternativeRouteOption(BaseModel):
    route_id: str
    distance_km: float
    duration_minutes: int
    distance_meters: int
    duration_seconds: int
    polyline: List[List[float]]
    summary: str


class AlternativeRoutesResponse(BaseModel):
    routes: List[AlternativeRouteOption]
