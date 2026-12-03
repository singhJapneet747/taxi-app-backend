from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.driver_document import VerificationStatus
from app.models.user import UserRole
from app.models.vehicle import VehicleType
from app.modules.customer.schema import UserResponse
from app.modules.rider.schema import DriverDocumentResponse


class AdminLoginRequest(BaseModel):
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    password: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def check_identifier(self):
        if bool(self.email) == bool(self.phone):
            raise ValueError("Provide either email or phone")
        return self


class AdminLoginResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str


class AdminUserResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    full_name: str
    email: EmailStr
    phone: str
    role: UserRole
    is_active: bool
    is_verified: bool
    profile_image_url: str | None = None
    language: str | None = None
    city: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    referral_code: str | None = None
    referred_by: int | None = None
    is_online: bool
    wallet_balance: Decimal
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedUsersResponse(BaseModel):
    items: list[AdminUserResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class VehicleCategoryCreateRequest(BaseModel):
    vehicle_type: VehicleType
    category_name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    seating_capacity: int = Field(ge=1, le=20)
    is_active: bool = True


class DocumentVerifyRequest(BaseModel):
    verification_status: VerificationStatus
    rejection_reason: str | None = None

    @model_validator(mode="after")
    def validate_status_and_reason(self):
        if self.verification_status not in (
            VerificationStatus.APPROVED,
            VerificationStatus.REJECTED,
        ):
            raise ValueError("verification_status must be 2 (Approved) or 3 (Rejected)")
        if self.verification_status == VerificationStatus.REJECTED and (
            not self.rejection_reason or not self.rejection_reason.strip()
        ):
            raise ValueError("rejection_reason is required when rejecting a document")
        return self


class PaginatedDocumentsResponse(BaseModel):
    items: list[DriverDocumentResponse]
    total: int
    page: int
    limit: int
    total_pages: int
