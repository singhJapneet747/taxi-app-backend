from datetime import datetime
from typing import List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field


class FareEstimateRequest(BaseModel):
    pickup_latitude: float = Field(..., ge=-90.0, le=90.0)
    pickup_longitude: float = Field(..., ge=-180.0, le=180.0)
    dropoff_latitude: float = Field(..., ge=-90.0, le=90.0)
    dropoff_longitude: float = Field(..., ge=-180.0, le=180.0)
    vehicle_category_id: Union[int, str] = Field(default=1)
    coupon_code: Optional[str] = None


class VehicleCategoryBrief(BaseModel):
    id: int
    name: str
    capacity: int


class FareEstimateResponse(BaseModel):
    distance_km: float
    duration_minutes: int
    distance_meters: int
    duration_seconds: int
    base_fare: float
    distance_fare: float
    time_fare: float
    additional_charges: float
    discount: float
    final_fare: float
    estimated_fare: float
    currency: str = "INR"
    vehicle_category: VehicleCategoryBrief
    coupon_applied: Optional[str] = None


class BookingCreateRequest(BaseModel):
    pickup_address: str = Field(..., min_length=1, max_length=500)
    pickup_latitude: float = Field(..., ge=-90.0, le=90.0)
    pickup_longitude: float = Field(..., ge=-180.0, le=180.0)
    dropoff_address: str = Field(..., min_length=1, max_length=500)
    dropoff_latitude: float = Field(..., ge=-90.0, le=90.0)
    dropoff_longitude: float = Field(..., ge=-180.0, le=180.0)
    vehicle_category_id: Union[int, str] = Field(default=1)
    coupon_code: Optional[str] = None


class BookingResponse(BaseModel):
    id: int
    customer_id: int
    driver_id: Optional[int] = None
    vehicle_category_id: Optional[int] = None
    vehicle_category_name: Optional[str] = None
    assigned_vehicle_id: Optional[int] = None
    pickup_address: str
    pickup_latitude: float
    pickup_longitude: float
    dropoff_address: str
    dropoff_latitude: float
    dropoff_longitude: float
    distance_km: float
    duration_minutes: int
    base_fare: float
    additional_charges: float
    discount: float
    final_fare: float
    estimated_fare: float
    coupon_code: Optional[str] = None
    status: str
    otp: Optional[str] = None
    payment_status: str = "pending"
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedBookingsResponse(BaseModel):
    results: List[BookingResponse]
    count: int


class BookingCancelRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class BookingRejectRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class BookingStatusUpdateRequest(BaseModel):
    status: str = Field(
        ...,
        description="Target booking status: accepted, driver_assigned, arrived, in_progress, completed",
    )
    otp: Optional[str] = Field(
        default=None,
        description="4-digit ride OTP required when transitioning to in_progress",
    )


class BookingTrackingBooking(BaseModel):
    id: int
    status: str
    pickup_latitude: float
    pickup_longitude: float
    dropoff_latitude: float
    dropoff_longitude: float
    pickup_address: Optional[str] = None
    dropoff_address: Optional[str] = None
    route_polyline: Optional[List[List[float]]] = None


class BookingTrackingDriver(BaseModel):
    id: int
    name: Optional[str] = None
    phone: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    last_updated: Optional[datetime] = None
    rating: Optional[float] = None
    vehicle_model: Optional[str] = None
    vehicle_plate: Optional[str] = None


class BookingTrackResponse(BaseModel):
    booking: BookingTrackingBooking
    driver: Optional[BookingTrackingDriver] = None
    driver_latitude: Optional[float] = None
    driver_longitude: Optional[float] = None
    eta_minutes: Optional[int] = None
