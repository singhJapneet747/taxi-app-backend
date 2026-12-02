from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.dependencies import bearer_scheme, get_current_user
from app.db.session import get_db
from app.models.user import User
from app.modules.auth import service as auth_service
from app.modules.auth.schema import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthTokenResponse,
    AuthUserResponse,
    ForgotPasswordRequest,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    ResetPasswordRequest,
    VerifyEmailRequest,
    VerifyPhoneRequest,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register/",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def register(payload: AuthRegisterRequest, db: Session = Depends(get_db)):
    return auth_service.register_user(db, payload)


@router.post(
    "/login/",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Login with email/phone, password, and optional role",
)
@router.post(
    "/login",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def login(payload: AuthLoginRequest, db: Session = Depends(get_db)):
    return auth_service.login_user(db, payload)


@router.post(
    "/logout/",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Logout and revoke access/refresh tokens",
)
@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def logout(
    payload: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    if credentials and credentials.credentials:
        auth_service.revoke_jwt_token(db, credentials.credentials, "access")
    if payload:
        refresh_tok = payload.refresh or payload.refresh_token
        if refresh_tok:
            auth_service.revoke_jwt_token(db, refresh_tok, "refresh")
    return {"message": "Logged out successfully"}


@router.post(
    "/token/refresh/",
    response_model=RefreshTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token using a refresh JWT",
)
@router.post(
    "/token/refresh",
    response_model=RefreshTokenResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    token_str = payload.refresh or payload.refresh_token or ""
    return auth_service.refresh_access_token(db, token_str)


@router.post(
    "/forgot-password/",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Request password reset OTP/instructions",
)
@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    return auth_service.forgot_password(db, payload)


@router.post(
    "/reset-password/",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Reset password with reset token or email + OTP",
)
@router.post(
    "/reset-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    return auth_service.reset_password(db, payload)


@router.get(
    "/me/",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get currently authenticated user",
)
@router.get(
    "/me",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_me(current_user: User = Depends(get_current_user)):
    return auth_service.serialize_auth_user(current_user)


@router.post(
    "/verify-email/",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify user email address",
)
@router.post(
    "/verify-email",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    return auth_service.verify_email(db, payload)


@router.post(
    "/verify-phone/",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify user phone number using OTP",
)
@router.post(
    "/verify-phone",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def verify_phone(payload: VerifyPhoneRequest, db: Session = Depends(get_db)):
    return auth_service.verify_phone(db, payload)
