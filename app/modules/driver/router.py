from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_db,
    require_driver,
    require_rider_onboarding_or_admin,
)
from app.models.user import User
from app.modules.auth.schema import AuthLoginRequest
from app.modules.driver import service as driver_service
from app.modules.driver.schema import (
    DriverAuthResponse,
    DriverAvailabilityRequest,
    DriverAvailabilityResponse,
    DriverDocumentItemResponse,
    DriverEarningsResponse,
    DriverLocationUpdateRequest,
    DriverLocationUpdateResponse,
    DriverProfileResponse,
    DriverRegisterRequest,
    NearbyDriversResponse,
    PaginatedDriverBookingsResponse,
)

router = APIRouter(prefix="/drivers", tags=["Drivers"])


@router.post(
    "/register/",
    response_model=DriverAuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new driver account",
)
@router.post(
    "/register",
    response_model=DriverAuthResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def register_driver(
    payload: DriverRegisterRequest,
    db: Session = Depends(get_db),
):
    return driver_service.register_driver(db, payload)


@router.post(
    "/login/",
    response_model=DriverAuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Login as a driver with password or OTP",
)
@router.post(
    "/login",
    response_model=DriverAuthResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def login_driver(payload: AuthLoginRequest, db: Session = Depends(get_db)):
    return driver_service.login_driver(db, payload)


@router.post(
    "/documents/",
    response_model=DriverDocumentItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a driver KYC / vehicle compliance document",
)
@router.post(
    "/documents",
    response_model=DriverDocumentItemResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def upload_document(
    document_type: str = Form(
        ...,
        description="Document type (driving_licence, aadhaar_card, vehicle_rc, vehicle_insurance, commercial_permit, pollution_certificate, or 1-6)",
    ),
    file: UploadFile = File(...),
    document_number: Optional[str] = Form(default=None),
    licence_number: Optional[str] = Form(default=None),
    date_of_birth: Optional[date] = Form(default=None),
    licence_expiry_date: Optional[date] = Form(default=None),
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_rider_onboarding_or_admin),
):
    return driver_service.upload_driver_document(
        db,
        driver=current_driver,
        document_type_raw=document_type,
        file=file,
        document_number=document_number,
        licence_number=licence_number,
        date_of_birth=date_of_birth,
        licence_expiry_date=licence_expiry_date,
    )


@router.get(
    "/profile/",
    response_model=DriverProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated driver profile, vehicles, and documents",
)
@router.get(
    "/profile",
    response_model=DriverProfileResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_driver_profile(
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_rider_onboarding_or_admin),
):
    return driver_service.serialize_driver_profile(db, current_driver)


@router.put(
    "/availability/",
    response_model=DriverAvailabilityResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle driver online/offline availability",
)
@router.put(
    "/availability",
    response_model=DriverAvailabilityResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_availability(
    payload: DriverAvailabilityRequest,
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_driver),
):
    return driver_service.update_driver_availability(
        db, current_driver, payload.is_online
    )


@router.get(
    "/earnings/",
    response_model=DriverEarningsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get driver earnings summary and completed trips",
)
@router.get(
    "/earnings",
    response_model=DriverEarningsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_driver_earnings(
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_rider_onboarding_or_admin),
):
    return driver_service.get_driver_earnings(db, current_driver)


@router.get(
    "/bookings/",
    response_model=PaginatedDriverBookingsResponse,
    status_code=status.HTTP_200_OK,
    summary="List driver assigned rides and available pending ride requests",
)
@router.get(
    "/bookings",
    response_model=PaginatedDriverBookingsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_driver_bookings(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_driver),
):
    return driver_service.list_driver_bookings(
        db,
        driver=current_driver,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )


@router.post(
    "/location/",
    response_model=DriverLocationUpdateResponse,
    status_code=status.HTTP_200_OK,
    summary="Update driver's current coordinates",
)
@router.post(
    "/location",
    response_model=DriverLocationUpdateResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_location(
    payload: DriverLocationUpdateRequest,
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_driver),
):
    return driver_service.update_driver_location(db, current_driver, payload)


@router.get(
    "/nearby/",
    response_model=NearbyDriversResponse,
    status_code=status.HTTP_200_OK,
    summary="Find nearby online drivers within radius",
)
@router.get(
    "/nearby",
    response_model=NearbyDriversResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_nearby_drivers(
    latitude: float = Query(..., ge=-90.0, le=90.0, description="Center latitude"),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="Center longitude"),
    radius_km: float = Query(default=5.0, ge=0.1, le=50.0, description="Search radius in kilometers"),
    db: Session = Depends(get_db),
):
    drivers = driver_service.find_nearby_drivers(
        db, latitude=latitude, longitude=longitude, radius_km=radius_km
    )
    return {"count": len(drivers), "drivers": drivers}
