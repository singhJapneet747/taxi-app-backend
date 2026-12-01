from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class DriverLocationUpdateRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class DriverLocationUpdateResponse(BaseModel):
    message: str
    driver_id: int
    latitude: float
    longitude: float
    last_updated: datetime


class NearbyDriverInfo(BaseModel):
    id: int
    name: str
    latitude: float
    longitude: float
    distance_km: float
    rating: float
    vehicle_model: Optional[str] = None
    vehicle_plate: Optional[str] = None
    is_online: bool
    last_updated: Optional[datetime] = None


class NearbyDriversResponse(BaseModel):
    count: int
    drivers: List[NearbyDriverInfo]
