from typing import Any, Generic, TypeVar

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Standard API envelope used for OpenAPI / Swagger documentation."""

    success: bool
    status: int
    message: str
    data: T | None = None


def _build_response(
    *,
    success: bool,
    status_code: int,
    message: str,
    data: Any,
) -> JSONResponse:
    payload = {
        "success": success,
        "status": status_code,
        "message": message,
        "data": jsonable_encoder(data),
    }
    return JSONResponse(status_code=status_code, content=payload)


def success_response(
    data: Any = None,
    message: str = "Success",
    status_code: int = status.HTTP_200_OK,
) -> JSONResponse:
    """Return a consistent JSON success response."""
    return _build_response(
        success=True,
        status_code=status_code,
        message=message,
        data=data,
    )


def error_response(
    message: str = "Something went wrong",
    status_code: int = status.HTTP_400_BAD_REQUEST,
    data: Any = None,
) -> JSONResponse:
    """Return a consistent JSON error response."""
    return _build_response(
        success=False,
        status_code=status_code,
        message=message,
        data=data,
    )

EMAIL_ALREADY_REGISTERED = "Email already registered"
PHONE_ALREADY_REGISTERED = "Phone number already registered"
USER_NOT_FOUND = "User not found"
INCORRECT_PASSWORD = "Incorrect password"
LOGIN_SUCCESSFULLY = "Login successfully"
ACCOUNT_INACTIVE = "Your account is inactive"
USER_FETCHED_SUCCESSFULLY = "User fetched successfully"
AVATAR_UPLOADED_SUCCESSFULLY = "Avatar uploaded successfully"
PROFILE_UPDATED_SUCCESSFULLY = "Profile updated successfully"
INVALID_REFERRAL_CODE = "Invalid referral code"
VEHICLE_CREATED_SUCCESSFULLY = "Vehicle registered successfully"
VEHICLE_FETCHED_SUCCESSFULLY = "Vehicle fetched successfully"
VEHICLES_FETCHED_SUCCESSFULLY = "Vehicles fetched successfully"
VEHICLE_NOT_FOUND = "Vehicle not found"
VEHICLE_IMAGE_UPLOADED_SUCCESSFULLY = "Vehicle image uploaded successfully"
CATEGORIES_FETCHED_SUCCESSFULLY = "Vehicle categories fetched successfully"
CATEGORY_CREATED_SUCCESSFULLY = "Vehicle category created successfully"
CATEGORY_NOT_FOUND = "Vehicle category not found"
DOCUMENT_UPLOADED_SUCCESSFULLY = "Document uploaded successfully"
DOCUMENTS_FETCHED_SUCCESSFULLY = "Documents fetched successfully"
DOCUMENT_FETCHED_SUCCESSFULLY = "Document fetched successfully"
DOCUMENT_NOT_FOUND = "Document not found"
DOCUMENT_VERIFIED_SUCCESSFULLY = "Document verification updated successfully"
USER_NOT_FOUND = "User not found"
OTP_SENT_SUCCESSFULLY = "OTP sent successfully"
INCORRECT_OTP = "Incorrect OTP"
OTP_EXPIRED = "OTP has expired"
OTP_ALREADY_USED = "OTP has already been used"
OTP_VERIFIED_SUCCESSFULLY = "OTP verified successfully"
INVALID_RESET_TOKEN = "Invalid or expired reset token"
PASSWORD_RESET_SUCCESSFULLY = "Password reset successfully"
RIDER_PENDING_APPROVAL = "Your rider account is pending admin approval"