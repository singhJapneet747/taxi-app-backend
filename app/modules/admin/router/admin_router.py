from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.core.response import ApiResponse
from app.db.session import get_db
from app.models.driver_document import DocumentType, VerificationStatus
from app.models.user import User
from app.models.vehicle import VehicleType
from app.modules.admin import controller as admin_controller
from app.modules.admin.schema import (
    AdminLoginRequest,
    AdminLoginResponse,
    AdminUserResponse,
    DocumentVerifyRequest,
    PaginatedDocumentsResponse,
    PaginatedUsersResponse,
    VehicleCategoryCreateRequest,
)
from app.modules.rider.schema import DriverDocumentResponse, VehicleCategoryResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post(
    "/login",
    response_model=ApiResponse[AdminLoginResponse],
    status_code=status.HTTP_200_OK,
)
def login_admin(payload: AdminLoginRequest, db: Session = Depends(get_db)):
    return admin_controller.login_admin(db, payload)


@router.get("/ping", response_model=ApiResponse[dict])
def admin_ping():
    return admin_controller.ping_admin()


@router.get("/riders", response_model=ApiResponse[PaginatedUsersResponse])
def get_riders(
    search: str | None = Query(default=None, description="Search by name, email, or phone"),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return admin_controller.list_riders(
        db,
        search=search,
        is_active=is_active,
        page=page,
        limit=limit,
    )


@router.get("/riders/{rider_id}", response_model=ApiResponse[AdminUserResponse])
def get_rider_by_id(rider_id: int, db: Session = Depends(get_db)):
    return admin_controller.get_rider_detail(db, rider_id)


@router.get("/customers", response_model=ApiResponse[PaginatedUsersResponse])
def get_customers(
    search: str | None = Query(default=None, description="Search by name, email, or phone"),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return admin_controller.list_customers(
        db,
        search=search,
        is_active=is_active,
        page=page,
        limit=limit,
    )


@router.get("/customers/{customer_id}", response_model=ApiResponse[AdminUserResponse])
def get_customer_by_id(customer_id: int, db: Session = Depends(get_db)):
    return admin_controller.get_customer_detail(db, customer_id)


@router.get("/vehicle-categories", response_model=ApiResponse[list[VehicleCategoryResponse]])
def get_vehicle_categories(
    vehicle_type: VehicleType | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return admin_controller.list_vehicle_categories(db, vehicle_type=vehicle_type)


@router.post(
    "/vehicle-categories",
    response_model=ApiResponse[VehicleCategoryResponse],
    status_code=status.HTTP_201_CREATED,
)
def create_vehicle_category(
    payload: VehicleCategoryCreateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_controller.create_vehicle_category(db, payload)


@router.get("/documents", response_model=ApiResponse[PaginatedDocumentsResponse])
def get_driver_documents(
    driver_id: int | None = Query(default=None, ge=1),
    document_type: DocumentType | None = Query(default=None),
    verification_status: VerificationStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_controller.list_driver_documents(
        db,
        driver_id=driver_id,
        document_type=document_type,
        verification_status=verification_status,
        page=page,
        limit=limit,
    )


@router.get("/documents/{document_id}", response_model=ApiResponse[DriverDocumentResponse])
def get_driver_document_by_id(
    document_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_controller.get_driver_document_detail(db, document_id)


@router.patch("/documents/{document_id}/verify", response_model=ApiResponse[DriverDocumentResponse])
def verify_driver_document(
    document_id: int,
    payload: DocumentVerifyRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_controller.verify_driver_document(db, document_id, payload)
