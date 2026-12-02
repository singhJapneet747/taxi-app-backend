from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_rider_onboarding
from app.core.response import ApiResponse
from app.db.session import get_db
from app.models.driver_document import DocumentType, VerificationStatus
from app.models.user import User
from app.models.vehicle import VehicleType
from app.modules.rider import controller as rider_controller
from app.modules.rider.schema import (
    DriverDocumentResponse,
    RiderAuthResponse,
    RiderLoginRequest,
    RiderRegisterRequest,
    VehicleCategoryResponse,
    VehicleCreateRequest,
    VehicleResponse,
)

router = APIRouter(prefix="/rider", tags=["Rider"])


@router.post(
    "/register",
    response_model=ApiResponse[RiderAuthResponse],
    status_code=status.HTTP_201_CREATED,
)
def register_rider(payload: RiderRegisterRequest, db: Session = Depends(get_db)):
    return rider_controller.register_rider(db, payload)


@router.post(
    "/login",
    response_model=ApiResponse[RiderAuthResponse],
    status_code=status.HTTP_200_OK,
)
def login_rider(payload: RiderLoginRequest, db: Session = Depends(get_db)):
    return rider_controller.login_rider(db, payload)

@router.post(
    "/vehicles",
    response_model=ApiResponse[VehicleResponse],
    status_code=status.HTTP_201_CREATED,
)
def register_vehicle(
    payload: VehicleCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.create_vehicle(db, current_user.id, payload)

@router.get("/vehicle-categories", response_model=ApiResponse[list[VehicleCategoryResponse]])
def get_vehicle_categories(
    vehicle_type: VehicleType | None = Query(default=None),
    db: Session = Depends(get_db),
    
):
    return rider_controller.list_vehicle_categories(db, vehicle_type=vehicle_type)



@router.get("/vehicles", response_model=ApiResponse[list[VehicleResponse]])
def get_my_vehicles(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.list_my_vehicles(db, current_user.id)


@router.get("/vehicles/{vehicle_id}", response_model=ApiResponse[VehicleResponse])
def get_my_vehicle_detail(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.get_my_vehicle(db, current_user.id, vehicle_id)


@router.post("/vehicles/{vehicle_id}/image", response_model=ApiResponse[VehicleResponse])
def upload_vehicle_image(
    vehicle_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.upload_vehicle_image(db, current_user.id, vehicle_id, file)


@router.post(
    "/documents",
    response_model=ApiResponse[DriverDocumentResponse],
    status_code=status.HTTP_201_CREATED,
)
def upload_driver_document(
    document_type: DocumentType = Form(...),
    document_number: str | None = Form(default=None),
    licence_number: str | None = Form(default=None),
    date_of_birth: date | None = Form(default=None),
    licence_expiry_date: date | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.upload_driver_document(
        db,
        driver_id=current_user.id,
        document_type=document_type,
        document_number=document_number,
        licence_number=licence_number,
        date_of_birth=date_of_birth,
        licence_expiry_date=licence_expiry_date,
        file=file,
    )


@router.get("/documents", response_model=ApiResponse[list[DriverDocumentResponse]])
def get_my_documents(
    document_type: DocumentType | None = Query(default=None),
    verification_status: VerificationStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.list_my_documents(
        db,
        current_user.id,
        document_type=document_type,
        verification_status=verification_status,
    )


@router.get("/documents/{document_id}", response_model=ApiResponse[DriverDocumentResponse])
def get_my_document_detail(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return rider_controller.get_my_document(db, current_user.id, document_id)
