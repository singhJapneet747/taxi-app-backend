from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.core.dependencies import require_rider_onboarding
from app.core.response import ApiResponse, success_response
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
from app.modules.vehicle.schema import VehicleUpdatePayload
from app.modules.booking import service as booking_service
from app.modules.booking.schema import BookingRejectRequest, BookingResponse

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


@router.patch("/vehicles/{vehicle_id}/availability", response_model=ApiResponse[VehicleResponse])
def change_vehicle_availability(
    vehicle_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    from app.modules.vehicle.schema import VehicleUpdatePayload
    from app.modules.vehicle import service as vehicle_service

    vehicle = vehicle_service.update_vehicle(
        db,
        vehicle_id=vehicle_id,
        current_user=current_user,
        payload=VehicleUpdatePayload(is_active=is_active),
    )
    return success_response(data=vehicle, message="Vehicle availability updated")


@router.put("/vehicles/{vehicle_id}", response_model=ApiResponse[VehicleResponse])
def update_my_vehicle(
    vehicle_id: int,
    payload: VehicleUpdatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    from app.modules.vehicle import service as vehicle_service
    vehicle = vehicle_service.update_vehicle(
        db,
        vehicle_id=vehicle_id,
        current_user=current_user,
        payload=payload,
    )
    return success_response(data=vehicle, message="Vehicle updated successfully")


@router.delete("/vehicles/{vehicle_id}")
def delete_my_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    from app.modules.vehicle import service as vehicle_service
    vehicle_service.delete_vehicle(
        db,
        vehicle_id=vehicle_id,
        current_user=current_user,
    )
    return success_response(data={"id": vehicle_id}, message="Vehicle deleted successfully")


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


@router.get("/rides/requests", response_model=list[BookingResponse])
def get_ride_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    from app.models.booking import Booking
    from app.models.booking_rejection import BookingRejection
    from app.models.vehicle_category import VehicleCategory
    from app.models.vehicle import Vehicle

    if not current_user.is_verified or not current_user.is_online:
        return []

    vehicles = list(
        db.scalars(
            select(Vehicle).where(
                Vehicle.driver_id == current_user.id,
                Vehicle.is_active.is_(True),
                Vehicle.verification_status == "approved",
            )
        ).all()
    )
    vehicle_category_ids = {vehicle.category_id for vehicle in vehicles}
    if not vehicle_category_ids:
        return []

    rejected_ids = set(
        db.scalars(
            select(BookingRejection.booking_id).where(
                BookingRejection.driver_id == current_user.id
            )
        ).all()
    )
    bookings = list(
        db.scalars(
            select(Booking)
            .where(
                Booking.status.in_(["pending", "searching", "driver_assigned"]),
                Booking.driver_id.is_(None)
                | (Booking.driver_id == current_user.id),
            )
            .order_by(Booking.id.desc())
        ).all()
    )
    return [
        booking_service.serialize_booking(booking, viewer=current_user)
        for booking in bookings
        if booking.id not in rejected_ids
        and (
            booking.vehicle_category_id is None
            or (
                (category := db.get(VehicleCategory, booking.vehicle_category_id))
                is not None
                and category.id in vehicle_category_ids
            )
        )
    ]


@router.post("/rides/{ride_id}/accept", response_model=BookingResponse)
def accept_ride_request(
    ride_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return booking_service.accept_booking(
        db,
        booking_id=ride_id,
        current_driver=current_user,
    )


@router.post("/rides/{ride_id}/reject", response_model=BookingResponse)
def reject_ride_request(
    ride_id: int,
    payload: BookingRejectRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    return booking_service.reject_booking(
        db,
        booking_id=ride_id,
        current_driver=current_user,
        reason=payload.reason if payload else None,
    )


@router.get("/rides/active", response_model=list[BookingResponse])
def get_active_rides(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding),
):
    from app.models.booking import Booking

    bookings = list(
        db.scalars(
            select(Booking)
            .where(
                Booking.driver_id == current_user.id,
                Booking.status.not_in(["completed", "cancelled"]),
            )
            .order_by(Booking.id.desc())
        ).all()
    )
    return [
        booking_service.serialize_booking(booking, viewer=current_user)
        for booking in bookings
    ]
