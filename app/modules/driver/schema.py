from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.modules.booking.schema import BookingResponse
from app.modules.vehicle.schema import VehicleItemResponse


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


class DriverRegisterRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=20)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    license_number: Optional[str] = Field(default=None, max_length=100)
    referral_code: Optional[str] = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.full_name and not self.first_name:
            raise ValueError("full_name or first_name is required")
        if self.confirm_password is not None and self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "full_name": "John Driver",
                "email": "driver@example.com",
                "phone": "+1234567890",
                "password": "Password@123",
                "license_number": "DL123456",
            }
        }
    )


class DriverDocumentItemResponse(BaseModel):
    id: int
    driver_id: int
    document_type: int
    document_type_name: str
    document_number: Optional[str] = None
    licence_number: Optional[str] = None
    date_of_birth: Optional[date] = None
    file_url: Optional[str] = None
    licence_document: Optional[str] = None
    licence_expiry_date: Optional[date] = None
    verification_status: int
    status: str
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DriverProfileResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    full_name: str
    email: EmailStr
    phone: str
    role: str = "rider"
    is_active: bool
    is_verified: bool
    verification_status: str
    rejection_reason: Optional[str] = None
    is_online: bool
    license_number: Optional[str] = None
    rating: float
    vehicle_model: Optional[str] = None
    vehicle_plate: Optional[str] = None
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    wallet_balance: float = 0.0
    profile_image_url: Optional[str] = None
    total_rides: int = 0
    completed_rides: int = 0
    total_earnings: float = 0.0
    documents: List[DriverDocumentItemResponse] = []
    vehicles: List[VehicleItemResponse] = []
    created_at: Optional[datetime] = None


class DriverAuthResponse(BaseModel):
    user: DriverProfileResponse
    access: str
    refresh: str


class DriverAvailabilityRequest(BaseModel):
    is_online: bool


class DriverAvailabilityResponse(BaseModel):
    is_online: bool


class DriverEarningsTripItem(BaseModel):
    booking_id: int
    pickup_address: str
    dropoff_address: str
    distance_km: float
    fare: float
    completed_at: Optional[datetime] = None


class DriverEarningsResponse(BaseModel):
    total_earnings: float
    today_earnings: float
    weekly_earnings: float
    monthly_earnings: float
    total_rides: int
    completed_rides: int
    wallet_balance: float
    currency: str = "INR"
    recent_trips: List[DriverEarningsTripItem] = []


class PaginatedDriverBookingsResponse(BaseModel):
    results: List[BookingResponse]
    count: int
