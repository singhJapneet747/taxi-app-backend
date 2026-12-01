from datetime import date

from fastapi import UploadFile, status
from sqlalchemy.orm import Session

from app.core import response
from app.core.file_upload import DOCUMENT_EXTENSIONS, IMAGE_EXTENSIONS, upload_file
from app.core.response import error_response, success_response
from app.core.security import create_access_token, hash_password, verify_password
from app.models.driver_document import DocumentType, VerificationStatus
from app.models.user import UserRole
from app.models.vehicle import VehicleType
from app.modules.customer import helper as customer_helper
from app.modules.customer import service as customer_service
from app.modules.customer.schema import UserResponse
from app.modules.rider import service as rider_service
from app.modules.rider.schema import (
    DriverDocumentResponse,
    RiderLoginRequest,
    RiderRegisterRequest,
    VehicleCategoryResponse,
    VehicleCreateRequest,
    VehicleResponse,
)


def register_rider(db: Session, payload: RiderRegisterRequest):
    """Register a rider and return an onboarding token for vehicle/document setup."""
    email = customer_helper.normalize_email(payload.email)
    phone = customer_helper.normalize_phone(payload.phone)
    role = UserRole.RIDER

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

    onboarding_token = create_access_token(
        data={"sub": str(user.id), "role": int(user.role), "scope": "onboarding"}
    )

    return success_response(
        data={
            "user": UserResponse.model_validate(user),
            "access_token": onboarding_token,
            "token_type": "bearer",
        },
        message="Rider registered successfully",
        status_code=status.HTTP_201_CREATED,
    )


def login_rider(db: Session, payload: RiderLoginRequest):
    """Authenticate an approved rider and return a full access token."""
    role = UserRole.RIDER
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

    if not user.is_verified:
        return error_response(
            message=response.RIDER_PENDING_APPROVAL,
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


def ping_rider():
    return success_response(
        data={"module": "rider", "status": "ok"},
        message="Rider module is healthy",
    )


def list_vehicle_categories(db: Session, vehicle_type: VehicleType | None = None):
    categories = rider_service.list_vehicle_categories(db, vehicle_type=vehicle_type)
    return success_response(
        data=[VehicleCategoryResponse.model_validate(c) for c in categories],
        message=response.CATEGORIES_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def create_vehicle(db: Session, driver_id: int, payload: VehicleCreateRequest):
    category = rider_service.get_vehicle_category_by_id(db, payload.category_id)
    if not category or not category.is_active:
        return error_response(
            message=response.CATEGORY_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if category.vehicle_type != int(payload.vehicle_type):
        return error_response(
            message="Selected category does not match vehicle_type",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    reg_number = payload.registration_number.strip().upper()
    if rider_service.get_vehicle_by_registration(db, reg_number):
        return error_response(
            message="Vehicle registration number already exists",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    vehicle = rider_service.create_vehicle(
        db,
        driver_id=driver_id,
        payload=payload,
        registration_number=reg_number,
    )
    return success_response(
        data=VehicleResponse.model_validate(vehicle),
        message=response.VEHICLE_CREATED_SUCCESSFULLY,
        status_code=status.HTTP_201_CREATED,
    )


def list_my_vehicles(db: Session, driver_id: int):
    vehicles = rider_service.list_driver_vehicles(db, driver_id)
    return success_response(
        data=[VehicleResponse.model_validate(v) for v in vehicles],
        message=response.VEHICLES_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def get_my_vehicle(db: Session, driver_id: int, vehicle_id: int):
    vehicle = rider_service.get_driver_vehicle_by_id(
        db, vehicle_id=vehicle_id, driver_id=driver_id
    )
    if not vehicle:
        return error_response(
            message=response.VEHICLE_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return success_response(
        data=VehicleResponse.model_validate(vehicle),
        message=response.VEHICLE_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def upload_vehicle_image(
    db: Session,
    driver_id: int,
    vehicle_id: int,
    file: UploadFile,
):
    vehicle = rider_service.get_driver_vehicle_by_id(
        db, vehicle_id=vehicle_id, driver_id=driver_id
    )
    if not vehicle:
        return error_response(
            message=response.VEHICLE_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    image_url = upload_file(file, folder="vehicles", allowed_extensions=IMAGE_EXTENSIONS)
    vehicle = rider_service.update_vehicle_image(db, vehicle, image_url)
    return success_response(
        data=VehicleResponse.model_validate(vehicle),
        message=response.VEHICLE_IMAGE_UPLOADED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def upload_driver_document(
    db: Session,
    *,
    driver_id: int,
    document_type: DocumentType,
    document_number: str | None,
    licence_number: str | None,
    date_of_birth: date | None,
    licence_expiry_date: date | None,
    file: UploadFile,
):
    file_url = upload_file(file, folder="documents", allowed_extensions=DOCUMENT_EXTENSIONS)
    doc = rider_service.create_driver_document(
        db,
        driver_id=driver_id,
        document_type=document_type,
        document_number=document_number,
        licence_number=licence_number,
        date_of_birth=date_of_birth,
        licence_document=file_url,
        licence_expiry_date=licence_expiry_date,
    )
    return success_response(
        data=DriverDocumentResponse.model_validate(doc),
        message=response.DOCUMENT_UPLOADED_SUCCESSFULLY,
        status_code=status.HTTP_201_CREATED,
    )


def list_my_documents(
    db: Session,
    driver_id: int,
    *,
    document_type: DocumentType | None = None,
    verification_status: VerificationStatus | None = None,
):
    docs = rider_service.list_driver_documents(
        db,
        driver_id=driver_id,
        document_type=document_type,
        verification_status=verification_status,
    )
    return success_response(
        data=[DriverDocumentResponse.model_validate(d) for d in docs],
        message=response.DOCUMENTS_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def get_my_document(db: Session, driver_id: int, document_id: int):
    doc = rider_service.get_driver_document_by_id(
        db, document_id=document_id, driver_id=driver_id
    )
    if not doc:
        return error_response(
            message=response.DOCUMENT_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return success_response(
        data=DriverDocumentResponse.model_validate(doc),
        message=response.DOCUMENT_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )

