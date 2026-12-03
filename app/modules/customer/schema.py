from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.user import UserRole


class RegisterRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=6, max_length=128)
    role: UserRole
    referral_code: str | None = Field(default=None, max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    otp: str | None = Field(default=None, min_length=4, max_length=4)
    role: UserRole = UserRole.CUSTOMER

    @model_validator(mode="after")
    def check_login_fields(self):
        if bool(self.email) == bool(self.phone):
            raise ValueError("Provide either email or phone")
        if bool(self.password) == bool(self.otp):
            raise ValueError("Provide either password or otp")
        return self
    
    
class ForgotPasswordRequest(BaseModel):
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=13)
    role: UserRole = UserRole.CUSTOMER

    @model_validator(mode="after")
    def check_email_or_phone(self):
        if not self.email and not self.phone:
            raise ValueError("Either email or phone is required")

        if self.email and self.phone:
            raise ValueError("Provide either email or phone, not both")

        return self


class VerifyOtpRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)
    otp: str = Field(min_length=6, max_length=6)


class VerifyOtpResponse(BaseModel):
    reset_token: str


class ResetPasswordRequest(BaseModel):
    reset_token: str
    new_password: str = Field(min_length=6, max_length=128)

class UserResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    full_name: str
    email: EmailStr
    phone: str
    role: UserRole
    is_active: bool
    profile_image_url: str | None = None
    language: str | None = None
    city: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    referral_code: str | None = None
    referred_by: int | None = None

    model_config = ConfigDict(from_attributes=True)

class LoginResponse(BaseModel):
    user: UserResponse
    access_token: str
    token_type: str



class UpdateProfileRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    language: str | None = Field(default=None, max_length=50)
    city: str | None = Field(default=None, max_length=100)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
