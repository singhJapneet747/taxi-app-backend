from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class VehicleCategoryItemResponse(BaseModel):
    id: int
    slug: Optional[str] = None
    name: str
    category_name: str
    vehicle_type: int
    description: Optional[str] = None
    capacity: int
    seating_capacity: int
    base_fare: float
    per_km_rate: float
    per_minute_rate: float
    minimum_fare: float
    icon_url: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VehicleCreatePayload(BaseModel):
    category_id: int = Field(..., ge=1)
    vehicle_type: Optional[int] = Field(default=None, ge=1, le=10)
    vehicle_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    brand: str = Field(..., min_length=1, max_length=100)
    model: str = Field(..., min_length=1, max_length=100)
    color: str = Field(..., min_length=1, max_length=50)
    registration_number: str = Field(..., min_length=2, max_length=30)
    seating_capacity: Optional[int] = Field(default=None, ge=1, le=20)
    driver_id: Optional[int] = Field(default=None, ge=1)
    is_active: bool = True


class VehicleUpdatePayload(BaseModel):
    category_id: Optional[int] = Field(default=None, ge=1)
    vehicle_type: Optional[int] = Field(default=None, ge=1, le=10)
    vehicle_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    brand: Optional[str] = Field(default=None, min_length=1, max_length=100)
    model: Optional[str] = Field(default=None, min_length=1, max_length=100)
    color: Optional[str] = Field(default=None, min_length=1, max_length=50)
    registration_number: Optional[str] = Field(default=None, min_length=2, max_length=30)
    seating_capacity: Optional[int] = Field(default=None, ge=1, le=20)
    is_active: Optional[bool] = None
    verification_status: Optional[str] = Field(default=None, pattern="^(pending|approved|rejected)$")


class VehicleItemResponse(BaseModel):
    id: int
    driver_id: int
    vehicle_type: int
    vehicle_name: str
    category_id: int
    category_name: Optional[str] = None
    brand: str
    model: str
    color: str
    registration_number: str
    seating_capacity: int
    vehicle_image: Optional[str] = None
    verification_status: str = "pending"
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
