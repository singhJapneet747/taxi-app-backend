from datetime import datetime
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class AuthUserResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    full_name: str
    email: EmailStr
    phone: str
    role: str
    is_active: bool
    is_verified: bool
    email_verified: bool = False
    phone_verified: bool = False
    verification_status: str = "pending"
    profile_image_url: Optional[str] = None
    avatar_url: Optional[str] = None
    language: Optional[str] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    referral_code: Optional[str] = None
    referred_by: Optional[int] = None
    is_online: bool = False
    wallet_balance: float = 0.0
    license_number: Optional[str] = None
    rating: float = 5.0
    vehicle_model: Optional[str] = None
    vehicle_plate: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AuthRegisterRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=20)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    role: Optional[Union[str, int]] = Field(default="customer")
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
                "full_name": "John Doe",
                "email": "john@example.com",
                "phone": "+1234567890",
                "password": "Password@123",
                "confirm_password": "Password@123",
            }
        }
    )


class AuthLoginRequest(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, min_length=7, max_length=20)
    password: Optional[str] = Field(default=None, min_length=1, max_length=128)
    otp: Optional[str] = Field(default=None, min_length=4, max_length=4)
    role: Optional[Union[str, int]] = Field(default=None)

    @model_validator(mode="after")
    def check_login_fields(self):
        if bool(self.email) == bool(self.phone):
            raise ValueError("Provide either email or phone")
        if bool(self.password) == bool(self.otp):
            raise ValueError("Provide either password or otp")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "john@example.com",
                "password": "Password@123",
                "role": "customer",
            }
        }
    )


class AuthTokenResponse(BaseModel):
    user: AuthUserResponse
    access: str
    refresh: str


class RefreshTokenRequest(BaseModel):
    refresh: Optional[str] = None
    refresh_token: Optional[str] = None

    @model_validator(mode="after")
    def check_token(self):
        if not self.refresh and not self.refresh_token:
            raise ValueError("refresh or refresh_token is required")
        return self


class RefreshTokenResponse(BaseModel):
    access: str
    refresh: str


class LogoutRequest(BaseModel):
    refresh: Optional[str] = None
    refresh_token: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    role: Optional[Union[str, int]] = Field(default=None)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=4)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    email: Optional[EmailStr] = None
    role: Optional[Union[str, int]] = Field(default=None)

    @model_validator(mode="after")
    def check_passwords(self):
        if self.confirm_password is not None and self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=4)
    email: Optional[EmailStr] = None
    role: Optional[Union[str, int]] = Field(default=None)


class VerifyPhoneRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=20)
    otp: str = Field(..., min_length=4, max_length=10)
    role: Optional[Union[str, int]] = Field(default=None)


class MessageResponse(BaseModel):
    message: str
    email_dispatched: Optional[bool] = None
