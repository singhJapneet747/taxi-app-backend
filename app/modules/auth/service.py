import hmac
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import response
from app.core.security import (
    create_access_token,
    create_email_verification_token,
    create_refresh_token,
    decode_access_token,
    decode_email_verification_token,
    decode_reset_token,
    hash_password,
    verify_password,
)
from app.models.otp import OtpPurpose
from app.models.revoked_token import RevokedToken
from app.models.user import User, UserRole
from app.modules.auth.schema import (
    AuthLoginRequest,
    AuthRegisterRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
    VerifyPhoneRequest,
)
from app.modules.customer import helper as customer_helper
from app.modules.customer import otp_service
from app.modules.customer import service as customer_service
from app.services.notifications import create_notification, send_email_if_configured

_ROLE_MAP = {
    "1": UserRole.CUSTOMER,
    "customer": UserRole.CUSTOMER,
    "2": UserRole.RIDER,
    "rider": UserRole.RIDER,
    "driver": UserRole.RIDER,
    "3": UserRole.ADMIN,
    "admin": UserRole.ADMIN,
    "manager": UserRole.ADMIN,
}
LOGIN_OTP = "0124"


def parse_role_input(role: str | int | UserRole | None) -> Optional[UserRole]:
    """Map frontend/backend role representations to internal UserRole enum."""
    if role is None:
        return None
    if isinstance(role, UserRole):
        return role
    key = str(role).strip().lower()
    if key not in _ROLE_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{role}'. Must be one of: customer, rider, driver, manager, admin",
        )
    return _ROLE_MAP[key]


def role_to_str(role: int | UserRole) -> str:
    """Convert internal UserRole integer to frontend string role."""
    r = int(role)
    if r == int(UserRole.CUSTOMER):
        return "customer"
    if r == int(UserRole.RIDER):
        return "rider"
    if r == int(UserRole.ADMIN):
        return "admin"
    return "customer"


def split_full_name(
    full_name: Optional[str],
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
) -> Tuple[str, str]:
    """Split a full name into (first_name, last_name)."""
    if first_name:
        return first_name.strip(), (last_name or "").strip()
    parts = (full_name or "").strip().split(None, 1)
    if not parts:
        return "User", ""
    return parts[0], parts[1] if len(parts) > 1 else ""


def serialize_auth_user(user: User) -> Dict[str, Any]:
    """Serialize a User ORM instance to frontend-compatible user payload."""
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.full_name or f"{user.first_name} {user.last_name}".strip(),
        "email": user.email,
        "phone": user.phone,
        "role": role_to_str(user.role),
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "email_verified": user.email_verified,
        "phone_verified": user.phone_verified,
        "verification_status": user.verification_status,
        "profile_image_url": user.profile_image_url,
        "avatar_url": user.profile_image_url,
        "language": user.language,
        "city": user.city,
        "latitude": float(user.latitude) if user.latitude is not None else None,
        "longitude": float(user.longitude) if user.longitude is not None else None,
        "referral_code": user.referral_code,
        "referred_by": user.referred_by,
        "is_online": user.is_online,
        "wallet_balance": float(user.wallet_balance) if user.wallet_balance is not None else 0.0,
        "license_number": user.license_number,
        "rating": float(user.rating) if user.rating is not None else 5.0,
        "vehicle_model": user.vehicle_model,
        "vehicle_plate": user.vehicle_plate,
        "created_at": user.created_at,
    }


def issue_token_pair(user: User) -> Dict[str, str]:
    """Issue fresh JWT access and refresh tokens for a user."""
    claims = {"sub": str(user.id), "role": int(user.role)}
    return {
        "access": create_access_token(claims),
        "refresh": create_refresh_token(claims),
    }


def revoke_jwt_token(db: Session, token: str, token_type: str) -> None:
    """Persist a JWT's jti into revoked_tokens if valid and not already revoked."""
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError:
        return
    jti = payload.get("jti")
    if not jti:
        return
    exists = db.scalar(select(RevokedToken.id).where(RevokedToken.jti == str(jti)))
    if exists is not None:
        return
    exp_ts = payload.get("exp")
    expires_at = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if exp_ts else None
    sub = payload.get("sub")
    user_id = int(sub) if sub and str(sub).isdigit() else None
    db.add(
        RevokedToken(
            jti=str(jti),
            token_type=token_type,
            user_id=user_id,
            expires_at=expires_at,
        )
    )
    db.commit()


def register_user(db: Session, payload: AuthRegisterRequest) -> Dict[str, Any]:
    """Register a customer (or rider if requested) and return user + JWT pair."""
    role = parse_role_input(payload.role) or UserRole.CUSTOMER
    if role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be self-registered",
        )

    email = customer_helper.normalize_email(payload.email)
    phone = customer_helper.normalize_phone(payload.phone)

    if customer_service.get_user_by_email(db, email=email, role=role):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.EMAIL_ALREADY_REGISTERED,
        )

    if customer_service.get_user_by_phone(db, phone=phone, role=role):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.PHONE_ALREADY_REGISTERED,
        )

    referred_by_id = None
    if payload.referral_code:
        referrer = customer_service.get_user_by_referral_code(
            db, payload.referral_code.strip().upper()
        )
        if not referrer:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=response.INVALID_REFERRAL_CODE,
            )
        referred_by_id = referrer.id

    first_name, last_name = split_full_name(
        payload.full_name, payload.first_name, payload.last_name
    )

    user = User(
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        hashed_password=hash_password(payload.password),
        role=role,
        referral_code=customer_service.generate_unique_referral_code(db),
        referred_by=referred_by_id,
        is_verified=(role == UserRole.CUSTOMER),
        verification_status="approved" if role == UserRole.CUSTOMER else "pending",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    create_notification(
        db,
        user_id=user.id,
        title="Welcome to Rydr",
        message=f"Hi {first_name}, your Rydr account is ready.",
        notification_type="system",
        commit=True,
    )

    tokens = issue_token_pair(user)
    return {
        "user": serialize_auth_user(user),
        **tokens,
    }


def authenticate_login(
    db: Session,
    payload: AuthLoginRequest,
    required_role: UserRole | None = None,
) -> User:
    """Authenticate with a password or the temporary static login OTP."""
    role = parse_role_input(payload.role)
    if required_role is not None:
        if role is not None and role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This login endpoint does not support the requested role",
            )
        role = required_role

    candidates: list[User] = []

    if payload.email:
        email = customer_helper.normalize_email(payload.email)
        query = select(User).where(User.email == email)
        if role is not None:
            query = query.where(User.role == int(role))
        candidates = list(db.scalars(query).all())
    elif payload.phone:
        phone = customer_helper.normalize_phone(payload.phone)
        query = select(User).where(User.phone == phone)
        if role is not None:
            query = query.where(User.role == int(role))
        candidates = list(db.scalars(query).all())

    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    valid_otp = payload.otp is not None and hmac.compare_digest(payload.otp, LOGIN_OTP)
    otp_candidates = [
        candidate
        for candidate in candidates
        if int(candidate.role) in (int(UserRole.CUSTOMER), int(UserRole.RIDER))
    ]
    if valid_otp and role is None and len(otp_candidates) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role is required when the identifier matches multiple accounts",
        )
    matched_user = next(
        (
            candidate
            for candidate in candidates
            if (valid_otp and candidate in otp_candidates)
            or (
                payload.password is not None
                and verify_password(payload.password, candidate.hashed_password)
            )
        ),
        None,
    )

    if not matched_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not matched_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=response.ACCOUNT_INACTIVE,
        )

    return matched_user


def login_user(
    db: Session,
    payload: AuthLoginRequest,
    required_role: UserRole | None = None,
) -> Dict[str, Any]:
    """Authenticate a user with role awareness and return user + access/refresh JWTs."""
    matched_user = authenticate_login(db, payload, required_role=required_role)
    tokens = issue_token_pair(matched_user)
    return {
        "user": serialize_auth_user(matched_user),
        **tokens,
    }


def refresh_access_token(db: Session, refresh_token: str) -> Dict[str, str]:
    """Validate a refresh token, rotate it, and issue a new access/refresh pair."""
    try:
        payload = decode_access_token(refresh_token)
        if payload.get("scope") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token scope",
            )
        user_id = int(payload.get("sub"))
        jti = payload.get("jti")
    except HTTPException:
        raise
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    if jti:
        revoked = db.scalar(
            select(RevokedToken.id).where(RevokedToken.jti == str(jti))
        )
        if revoked is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked",
            )

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    revoke_jwt_token(db, refresh_token, "refresh")
    return issue_token_pair(user)


def forgot_password(db: Session, payload: ForgotPasswordRequest) -> Dict[str, Any]:
    """Create a password reset OTP and email reset token if the account exists."""
    role = parse_role_input(payload.role)
    email = customer_helper.normalize_email(payload.email)
    query = select(User).where(User.email == email)
    if role is not None:
        query = query.where(User.role == int(role))
    user = db.scalars(query).first()

    if not user:
        return {
            "message": "If an account with that email exists, password reset instructions have been sent.",
            "email_dispatched": False,
        }

    user_role_name = UserRole(int(user.role)).name.lower()
    otp_code = otp_service.generate_otp(
        db,
        identifier=email,
        user_type=user_role_name,
        purpose=OtpPurpose.FORGOT_PASSWORD,
        user_id=user.id,
        expiry_minutes=15,
    )
    dispatched = send_email_if_configured(
        email,
        "Rydr Password Reset OTP",
        f"Your Rydr password reset code is: {otp_code} (valid for 15 minutes).",
    )
    return {
        "message": "If an account with that email exists, password reset instructions have been sent.",
        "email_dispatched": dispatched,
    }


def reset_password(db: Session, payload: ResetPasswordRequest) -> Dict[str, str]:
    """Reset password via signed reset JWT or (email + 6-digit OTP)."""
    token = payload.token.strip()

    # Path 1: 6-digit OTP with email
    if payload.email and token.isdigit() and len(token) == 6:
        email = customer_helper.normalize_email(payload.email)
        role = parse_role_input(payload.role)
        query = select(User).where(User.email == email)
        if role is not None:
            query = query.where(User.role == int(role))
        user = db.scalars(query).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=response.USER_NOT_FOUND,
            )
        user_role_name = UserRole(int(user.role)).name.lower()
        otp_record, err = otp_service.verify_otp(
            db,
            identifier=email,
            user_type=user_role_name,
            purpose=OtpPurpose.FORGOT_PASSWORD,
            otp_code=token,
        )
        if err or not otp_record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=err or response.INCORRECT_OTP,
            )
        customer_service.update_customer_password(
            db, user=user, hashed_password=hash_password(payload.password)
        )
        otp_service.mark_otp_used(db, otp_record)
        return {"message": response.PASSWORD_RESET_SUCCESSFULLY}

    # Path 2: Signed reset JWT token
    token_data = decode_reset_token(token)
    identifier = token_data.get("sub")
    user_type = token_data.get("user_type")
    jti = token_data.get("jti")
    if not identifier or not user_type or not jti:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.INVALID_RESET_TOKEN,
        )
    try:
        otp_id = int(jti)
        role_enum = UserRole[user_type.upper()]
    except (ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.INVALID_RESET_TOKEN,
        )

    otp_record = otp_service.get_valid_verified_otp(
        db,
        otp_id=otp_id,
        identifier=identifier,
        user_type=user_type,
        purpose=OtpPurpose.FORGOT_PASSWORD,
    )
    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=response.INVALID_RESET_TOKEN,
        )
    user = customer_service.get_user_by_identifier(
        db, identifier=identifier, role=role_enum
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=response.USER_NOT_FOUND,
        )
    customer_service.update_customer_password(
        db, user=user, hashed_password=hash_password(payload.password)
    )
    otp_service.mark_otp_used(db, otp_record)
    return {"message": response.PASSWORD_RESET_SUCCESSFULLY}


def verify_email(db: Session, payload: VerifyEmailRequest) -> Dict[str, str]:
    """Verify a user's email using either a signed email-verify token or (email + OTP)."""
    token = payload.token.strip()
    if payload.email and token.isdigit() and len(token) == 6:
        email = customer_helper.normalize_email(payload.email)
        role = parse_role_input(payload.role)
        query = select(User).where(User.email == email)
        if role is not None:
            query = query.where(User.role == int(role))
        user = db.scalars(query).first()
        if not user:
            raise HTTPException(status_code=404, detail=response.USER_NOT_FOUND)
        user_role_name = UserRole(int(user.role)).name.lower()
        otp_record, err = otp_service.verify_otp(
            db,
            identifier=email,
            user_type=user_role_name,
            purpose=OtpPurpose.EMAIL_VERIFY,
            otp_code=token,
        )
        if err or not otp_record:
            raise HTTPException(status_code=400, detail=err or response.INCORRECT_OTP)
        user.email_verified = True
        otp_service.mark_otp_used(db, otp_record)
        db.commit()
        return {"message": "Email verified successfully"}

    data = decode_email_verification_token(token)
    jti = data.get("jti")
    if jti and db.scalar(select(RevokedToken.id).where(RevokedToken.jti == str(jti))) is not None:
        raise HTTPException(status_code=400, detail="Verification token already used")

    user_id = int(data["sub"])
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=response.USER_NOT_FOUND)
    user.email_verified = True
    if jti:
        db.add(RevokedToken(jti=str(jti), token_type="email_verify", user_id=user.id))
    db.commit()
    return {"message": "Email verified successfully"}


def verify_phone(db: Session, payload: VerifyPhoneRequest) -> Dict[str, str]:
    """Verify a user's phone number using an OTP stored in the otps table."""
    phone = customer_helper.normalize_phone(payload.phone)
    role = parse_role_input(payload.role)
    query = select(User).where(User.phone == phone)
    if role is not None:
        query = query.where(User.role == int(role))
    user = db.scalars(query).first()
    if not user:
        raise HTTPException(status_code=404, detail=response.USER_NOT_FOUND)

    user_role_name = UserRole(int(user.role)).name.lower()
    otp_record, err = otp_service.verify_otp(
        db,
        identifier=phone,
        user_type=user_role_name,
        purpose=OtpPurpose.PHONE_VERIFY,
        otp_code=payload.otp.strip(),
    )
    if err or not otp_record:
        raise HTTPException(status_code=400, detail=err or response.INCORRECT_OTP)

    user.phone_verified = True
    otp_service.mark_otp_used(db, otp_record)
    db.commit()
    return {"message": "Phone verified successfully"}
