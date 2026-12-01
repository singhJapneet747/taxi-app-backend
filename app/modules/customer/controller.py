from app.core import response
from fastapi import status, UploadFile
from sqlalchemy.orm import Session

from app.core.response import error_response, success_response
from app.core.security import (
    create_access_token,
    create_reset_token,
    decode_reset_token,
    hash_password,
    verify_password,
)
from app.models.otp import OtpPurpose
from app.models.user import UserRole
from app.modules.customer import helper as customer_helper, otp_service
from app.modules.customer import service as customer_service
from app.modules.customer.schema import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserResponse,
    VerifyOtpRequest,
)


def ping_customer():
    return success_response(
        data={"module": "customer", "status": "ok"},
        message="Customer module is healthy",
    )


def register(db: Session, payload: RegisterRequest):
    """Handle customer registration flow using helper + DB service + response helper."""
    email = customer_helper.normalize_email(payload.email)
    phone = customer_helper.normalize_phone(payload.phone)
    role=payload.role

    if customer_service.get_user_by_email(db, email=email, role=role):
        return error_response(
            message=response.EMAIL_ALREADY_REGISTERED,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if customer_service.get_user_by_phone(db, phone=phone, role=role):
        return error_response(
            message=response.PHONE_ALREADY_REGISTERED,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    referred_by_id = None
    if payload.referral_code:
        referrer = customer_service.get_user_by_referral_code(
            db, payload.referral_code.strip().upper()
        )
        if not referrer:
            return error_response(
                message=response.INVALID_REFERRAL_CODE,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        referred_by_id = referrer.id

    user = customer_service.create_customer(
        db,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        email=email,
        phone=phone,
        role=role,
        hashed_password=hash_password(payload.password),
        referred_by=referred_by_id,
    )

    return success_response(
        data=UserResponse.model_validate(user),
        message="User registered successfully",
        status_code=status.HTTP_201_CREATED,
    )

def login(db: Session, payload: LoginRequest):
    role = payload.role
    user = None

    if payload.email:
        email = customer_helper.normalize_email(payload.email)
        user = customer_service.get_user_by_email(db, email=email, role=role)
    elif payload.phone:
        phone = customer_helper.normalize_phone(payload.phone)
        user = customer_service.get_user_by_phone(db, phone=phone, role=role)

    if not user:
        return error_response(
            message=response.USER_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if not verify_password(payload.password, user.hashed_password):
        return error_response(
            message=response.INCORRECT_PASSWORD,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not user.is_active:
        return error_response(
            message=response.ACCOUNT_INACTIVE,
            status_code=status.HTTP_403_FORBIDDEN,
        )

    access_token = create_access_token(
        data={"sub": str(user.id), "role": int(user.role), "scope": "access"}
    )

    return success_response(
        data={
            "user": UserResponse.model_validate(user),
            "access_token": access_token,
            "token_type": "bearer",
        },
        message=response.LOGIN_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )
    
    
        
def forgot_password(db: Session, payload: ForgotPasswordRequest):
    """Generate and send a forgot-password OTP for a customer."""
    role = payload.role

    if payload.email:
        identifier = customer_helper.normalize_email(payload.email)
        user = customer_service.get_user_by_email(db, email=identifier, role=role)
    else:
        identifier = customer_helper.normalize_phone(payload.phone)
        user = customer_service.get_user_by_phone(db, phone=identifier, role=role)

    if not user:
        return error_response(
            message=response.USER_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    otp = otp_service.generate_otp(
        db,
        identifier=identifier,
        user_type=role.name.lower(),
        purpose=OtpPurpose.FORGOT_PASSWORD,
        user_id=user.id,
    )

    return success_response(
        message=response.OTP_SENT_SUCCESSFULLY,
        data=otp,
    )


def verify_otp(db: Session, payload: VerifyOtpRequest):
    """Verify a customer's forgot-password OTP and return a short-lived reset token."""
    raw_identifier = payload.identifier
    identifier = (
        customer_helper.normalize_email(raw_identifier)
        if "@" in raw_identifier
        else customer_helper.normalize_phone(raw_identifier)
    )
    user_type = UserRole.CUSTOMER.name.lower()

    otp_record, error_msg = otp_service.verify_otp(
        db,
        identifier=identifier,
        user_type=user_type,
        purpose=OtpPurpose.FORGOT_PASSWORD,
        otp_code=payload.otp,
    )
    if error_msg or not otp_record:
        return error_response(
            message=error_msg or response.INCORRECT_OTP,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    reset_token = create_reset_token(
        identifier=identifier,
        user_type=user_type,
        otp_id=otp_record.id,
    )

    return success_response(
        data={"reset_token": reset_token},
        message=response.OTP_VERIFIED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def reset_password(db: Session, payload: ResetPasswordRequest):
    """Validate reset token, update the customer's password, and consume the OTP."""
    token_data = decode_reset_token(payload.reset_token)
    identifier = token_data.get("sub")
    user_type = token_data.get("user_type")
    jti = token_data.get("jti")

    if not identifier or user_type != UserRole.CUSTOMER.name.lower() or not jti:
        return error_response(
            message=response.INVALID_RESET_TOKEN,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        otp_id = int(jti)
    except ValueError:
        return error_response(
            message=response.INVALID_RESET_TOKEN,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    otp_record = otp_service.get_valid_verified_otp(
        db,
        otp_id=otp_id,
        identifier=identifier,
        user_type=user_type,
        purpose=OtpPurpose.FORGOT_PASSWORD,
    )
    if not otp_record:
        return error_response(
            message=response.INVALID_RESET_TOKEN,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = customer_service.get_user_by_identifier(
        db,
        identifier=identifier,
        role=UserRole.CUSTOMER,
    )
    if not user:
        return error_response(
            message=response.USER_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    customer_service.update_customer_password(
        db,
        user=user,
        hashed_password=hash_password(payload.new_password),
    )
    otp_service.mark_otp_used(db, otp_record)

    return success_response(
        message=response.PASSWORD_RESET_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


    

def get_customer(db:Session,id:int):
    user= customer_service.get_user_by_id(db,id)
    if not user:
        return error_response(
            message=response.USER_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return success_response(
        data=UserResponse.model_validate(user),
        message=response.USER_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )
    
async def upload_avatar(db:Session,id:int,file:UploadFile):
    user=customer_service.get_user_by_id(db,id)
    
    if not user:
        return error_response(
            message=response.USER_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )
        
    user=customer_service.update_customer_avatar(db,id,file)
    return success_response(
        data=UserResponse.model_validate(user),
        message=response.AVATAR_UPLOADED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def update_profile(db:Session,id:int,payload:UpdateProfileRequest):
    user=customer_service.get_user_by_id(db,id)
    if not user:
        return error_response(
            message=response.USER_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )
    user=customer_service.update_customer_profile(db,id,payload)
    return success_response(
        data=UserResponse.model_validate(user),
        message=response.PROFILE_UPDATED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )