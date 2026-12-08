from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.driver_document import DocumentType, VerificationStatus
from app.models.vehicle import VehicleType
from app.modules.customer.schema import UserResponse


class RiderRegisterRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=6, max_length=128)
    referral_code: str | None = Field(default=None, max_length=20)


class RiderLoginRequest(BaseModel):
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    otp: str | None = Field(default=None, min_length=4, max_length=4)

    @model_validator(mode="after")
    def check_login_fields(self):
        if bool(self.email) == bool(self.phone):
            raise ValueError("Provide either email or phone")
        if bool(self.password) == bool(self.otp):
            raise ValueError("Provide either password or otp")
        return self


class RiderAuthResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str


class VehicleCategoryResponse(BaseModel):
    id: int
    vehicle_type: VehicleType
    category_name: str
    description: str | None = None
    seating_capacity: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VehicleCreateRequest(BaseModel):
    vehicle_type: VehicleType
    vehicle_name: str = Field(min_length=1, max_length=100)
    category_id: int = Field(ge=1)
    brand: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=100)
    color: str = Field(min_length=1, max_length=50)
    registration_number: str = Field(min_length=3, max_length=30)
    seating_capacity: int = Field(ge=1, le=20)


class VehicleResponse(BaseModel):
    id: int
    driver_id: int
    vehicle_type: VehicleType
    vehicle_name: str
    category_id: int
    brand: str
    model: str
    color: str
    registration_number: str
    seating_capacity: int
    vehicle_image: str | None = None
    verification_status: str = "pending"
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DriverDocumentResponse(BaseModel):
    id: int
    driver_id: int
    document_type: DocumentType
    document_number: str | None = None
    licence_number: str | None = None
    date_of_birth: date | None = None
    licence_document: str | None = None
    licence_expiry_date: date | None = None
    verification_status: VerificationStatus
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

