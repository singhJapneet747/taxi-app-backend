from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.modules.auth.schema import AuthUserResponse
from app.modules.booking.schema import BookingResponse
from app.modules.driver.schema import DriverProfileResponse


class AdminDriverVerifyRequest(BaseModel):
    status: Literal["approved", "rejected"]
    reason: Optional[str] = Field(default=None, max_length=500)


class PaginatedAdminDriversResponse(BaseModel):
    results: List[DriverProfileResponse]
    count: int


class PaginatedAdminCustomersResponse(BaseModel):
    results: List[AuthUserResponse]
    count: int


class PaginatedAdminBookingsResponse(BaseModel):
    results: List[BookingResponse]
    count: int


class AdminDashboardStatsResponse(BaseModel):
    total_customers: int
    total_drivers: int
    verified_drivers: int
    pending_drivers: int
    online_drivers: int
    total_bookings: int
    active_bookings: int
    completed_bookings: int
    cancelled_bookings: int
    total_revenue: float
    today_revenue: float
    open_support_tickets: int
    recent_bookings: List[BookingResponse] = []


class PlatformSettingsResponse(BaseModel):
    id: int
    platform_name: str
    support_email: str
    support_phone: str
    currency: str
    default_search_radius_km: float
    base_commission_percentage: float
    tax_percentage: float
    surge_multiplier: float
    auto_assign_driver: bool
    maintenance_mode: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlatformSettingsUpdateRequest(BaseModel):
    platform_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    support_email: Optional[str] = Field(default=None, max_length=255)
    support_phone: Optional[str] = Field(default=None, max_length=30)
    currency: Optional[str] = Field(default=None, min_length=1, max_length=10)
    default_search_radius_km: Optional[float] = Field(default=None, ge=0.5, le=100.0)
    base_commission_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    tax_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    surge_multiplier: Optional[float] = Field(default=None, ge=0.5, le=10.0)
    auto_assign_driver: Optional[bool] = None
    maintenance_mode: Optional[bool] = None
