import math

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core import response
from app.core.response import error_response, success_response
from app.core.security import create_access_token
from app.models.driver_document import DocumentType, VerificationStatus
from app.models.user import UserRole
from app.models.vehicle import VehicleType
from app.modules.admin import service as admin_service
from app.modules.auth import service as auth_service
from app.modules.auth.schema import AuthLoginRequest
from app.modules.customer.schema import UserResponse
from app.modules.admin.schema import (
    AdminLoginRequest,
    AdminUserResponse,
    DocumentVerifyRequest,
    VehicleCategoryCreateRequest,
)
from app.modules.rider import service as rider_service
from app.modules.rider.schema import DriverDocumentResponse, VehicleCategoryResponse


def _paginated_response(items: list, *, total: int, page: int, limit: int, message: str):
    total_pages = math.ceil(total / limit) if total > 0 else 0
    return success_response(
        data={
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
        },
        message=message,
        status_code=status.HTTP_200_OK,
    )


def _list_users_by_role(
    db: Session,
    *,
    role: UserRole,
    label: str,
    search: str | None,
    is_active: bool | None,
    page: int,
    limit: int,
):
    users, total = admin_service.list_users_by_role(
        db,
        role=role,
        search=search,
        is_active=is_active,
        page=page,
        limit=limit,
    )
    return _paginated_response(
        [AdminUserResponse.model_validate(u) for u in users],
        total=total,
        page=page,
        limit=limit,
        message=f"{label} fetched successfully",
    )


def _get_user_detail_by_role(
    db: Session,
    *,
    user_id: int,
    role: UserRole,
    label: str,
):
    user = admin_service.get_user_by_id_and_role(db, user_id=user_id, role=role)
    if not user:
        return error_response(
            message=f"{label} not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return success_response(
        data=AdminUserResponse.model_validate(user),
        message=f"{label} details fetched successfully",
        status_code=status.HTTP_200_OK,
    )


def ping_admin():
    return success_response(
        data={"module": "admin", "status": "ok"},
        message="Admin module is healthy",
    )


def login_admin(db: Session, payload: AdminLoginRequest):
    login_payload = AuthLoginRequest(
        email=payload.email,
        phone=payload.phone,
        password=payload.password,
        role="admin",
    )
    try:
        user = auth_service.authenticate_login(
            db, login_payload, required_role=UserRole.ADMIN
        )
    except HTTPException as exc:
        message = (
            response.ACCOUNT_INACTIVE
            if exc.detail == response.ACCOUNT_INACTIVE
            else "Invalid credentials"
        )
        return error_response(message=message, status_code=exc.status_code)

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


def list_riders(
    db: Session,
    *,
    search: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    limit: int = 10,
):
    return _list_users_by_role(
        db,
        role=UserRole.RIDER,
        label="Riders",
        search=search,
        is_active=is_active,
        page=page,
        limit=limit,
    )


def get_rider_detail(db: Session, rider_id: int):
    return _get_user_detail_by_role(
        db,
        user_id=rider_id,
        role=UserRole.RIDER,
        label="Rider",
    )


def list_customers(
    db: Session,
    *,
    search: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    limit: int = 10,
):
    return _list_users_by_role(
        db,
        role=UserRole.CUSTOMER,
        label="Customers",
        search=search,
        is_active=is_active,
        page=page,
        limit=limit,
    )


def get_customer_detail(db: Session, customer_id: int):
    return _get_user_detail_by_role(
        db,
        user_id=customer_id,
        role=UserRole.CUSTOMER,
        label="Customer",
    )


def list_vehicle_categories(db: Session, vehicle_type: VehicleType | None = None):
    categories = rider_service.list_vehicle_categories(
        db,
        vehicle_type=vehicle_type,
        active_only=False,
    )
    return success_response(
        data=[VehicleCategoryResponse.model_validate(c) for c in categories],
        message=response.CATEGORIES_FETCHED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )


def create_vehicle_category(db: Session, payload: VehicleCategoryCreateRequest):
    existing = admin_service.get_vehicle_category_by_type_and_name(
        db,
        vehicle_type=payload.vehicle_type,
        category_name=payload.category_name,
    )
    if existing:
        return error_response(
            message="Vehicle category already exists for this vehicle type",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    category = admin_service.create_vehicle_category(db, payload)
    return success_response(
        data=VehicleCategoryResponse.model_validate(category),
        message=response.CATEGORY_CREATED_SUCCESSFULLY,
        status_code=status.HTTP_201_CREATED,
    )


def list_driver_documents(
    db: Session,
    *,
    driver_id: int | None = None,
    document_type: DocumentType | None = None,
    verification_status: VerificationStatus | None = None,
    page: int = 1,
    limit: int = 10,
):
    docs, total = admin_service.list_driver_documents(
        db,
        driver_id=driver_id,
        document_type=document_type,
        verification_status=verification_status,
        page=page,
        limit=limit,
    )
    return _paginated_response(
        [DriverDocumentResponse.model_validate(d) for d in docs],
        total=total,
        page=page,
        limit=limit,
        message=response.DOCUMENTS_FETCHED_SUCCESSFULLY,
    )


def get_driver_document_detail(db: Session, document_id: int):
    doc = admin_service.get_driver_document_by_id(db, document_id)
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


def verify_driver_document(
    db: Session,
    document_id: int,
    payload: DocumentVerifyRequest,
):
    doc = admin_service.get_driver_document_by_id(db, document_id)
    if not doc:
        return error_response(
            message=response.DOCUMENT_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    doc = admin_service.update_document_verification(
        db,
        document=doc,
        verification_status=payload.verification_status,
        rejection_reason=payload.rejection_reason,
    )
    return success_response(
        data=DriverDocumentResponse.model_validate(doc),
        message=response.DOCUMENT_VERIFIED_SUCCESSFULLY,
        status_code=status.HTTP_200_OK,
    )
