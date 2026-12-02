import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_driver
from app.db.session import SessionLocal, get_db
from app.models.user import User
from app.modules.booking import service as booking_service
from app.modules.booking.schema import (
    BookingCancelRequest,
    BookingCreateRequest,
    BookingRejectRequest,
    BookingResponse,
    BookingStatusUpdateRequest,
    BookingTrackResponse,
    FareEstimateRequest,
    FareEstimateResponse,
    PaginatedBookingsResponse,
)

router = APIRouter(prefix="/bookings", tags=["Bookings & Tracking"])


@router.post(
    "/estimate/",
    response_model=FareEstimateResponse,
    status_code=status.HTTP_200_OK,
    summary="Estimate fare for route and vehicle category",
)
@router.post(
    "/estimate",
    response_model=FareEstimateResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def estimate_fare(
    payload: FareEstimateRequest,
    db: Session = Depends(get_db),
):
    return await booking_service.estimate_fare(db, payload)


@router.post(
    "/",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new ride booking",
)
@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_booking(
    payload: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await booking_service.create_booking(db, current_user, payload)


@router.get(
    "/",
    response_model=PaginatedBookingsResponse,
    status_code=status.HTTP_200_OK,
    summary="List bookings with pagination and filtering",
)
@router.get(
    "",
    response_model=PaginatedBookingsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_bookings(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return booking_service.list_bookings(
        db,
        current_user=current_user,
        status_filter=status_filter,
        search=search,
        page=page,
        limit=limit,
    )


@router.get(
    "/{booking_id}/",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Get booking details",
)
@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_booking_detail(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return booking_service.get_booking_detail(db, booking_id, current_user)


@router.post(
    "/{booking_id}/cancel/",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a ride booking",
)
@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def cancel_booking(
    booking_id: int,
    payload: BookingCancelRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return booking_service.cancel_booking(
        db,
        booking_id=booking_id,
        current_user=current_user,
        reason=payload.reason if payload else None,
    )


@router.post(
    "/{booking_id}/accept/",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Driver accepts a ride request",
)
@router.post(
    "/{booking_id}/accept",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def accept_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_driver),
):
    return booking_service.accept_booking(
        db, booking_id=booking_id, current_driver=current_driver
    )


@router.post(
    "/{booking_id}/reject/",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Driver rejects a ride request",
)
@router.post(
    "/{booking_id}/reject",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def reject_booking(
    booking_id: int,
    payload: BookingRejectRequest | None = None,
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_driver),
):
    return booking_service.reject_booking(
        db,
        booking_id=booking_id,
        current_driver=current_driver,
        reason=payload.reason if payload else None,
    )


@router.patch(
    "/{booking_id}/status/",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Update booking ride lifecycle status (OTP required for in_progress)",
)
@router.patch(
    "/{booking_id}/status",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_driver: User = Depends(require_driver),
):
    return booking_service.update_booking_status(
        db,
        booking_id=booking_id,
        current_user=current_driver,
        new_status=payload.status,
        otp=payload.otp,
    )


@router.get(
    "/{booking_id}/track/",
    response_model=BookingTrackResponse,
    status_code=status.HTTP_200_OK,
    summary="Get live booking and driver tracking information",
)
@router.get(
    "/{booking_id}/track",
    response_model=BookingTrackResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def track_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return booking_service.get_booking_tracking(db, booking_id, current_user)


@router.websocket("/{booking_id}/ws/track")
async def websocket_track_booking(websocket: WebSocket, booking_id: int):
    """WebSocket endpoint for real-time booking and driver location streaming."""
    await websocket.accept()
    db = SessionLocal()
    try:
        while True:
            booking = db.get(booking_service.Booking, booking_id)
            if not booking:
                await websocket.send_json({"error": "Booking not found"})
                break

            driver_info = None
            eta = None
            if booking.driver_id:
                driver = db.get(User, booking.driver_id)
                if driver:
                    driver_info = {
                        "id": driver.id,
                        "latitude": driver.current_latitude,
                        "longitude": driver.current_longitude,
                        "last_updated": driver.last_location_updated_at.isoformat() if driver.last_location_updated_at else None,
                    }
                    if driver.current_latitude is not None and driver.current_longitude is not None:
                        target_lat = booking.pickup_latitude if booking.status in ("driver_assigned", "accepted") else booking.dropoff_latitude
                        target_lon = booking.pickup_longitude if booking.status in ("driver_assigned", "accepted") else booking.dropoff_longitude
                        _, dur_m, _, _ = booking_service.estimate_road_distance_and_duration(
                            driver.current_latitude, driver.current_longitude, target_lat, target_lon
                        )
                        eta = dur_m

            data = {
                "booking": {
                    "id": booking.id,
                    "status": booking.status,
                    "pickup_latitude": booking.pickup_latitude,
                    "pickup_longitude": booking.pickup_longitude,
                    "dropoff_latitude": booking.dropoff_latitude,
                    "dropoff_longitude": booking.dropoff_longitude,
                },
                "driver": driver_info,
                "eta_minutes": eta,
            }
            await websocket.send_json(data)
            await asyncio.sleep(4)
    except WebSocketDisconnect:
        pass
    finally:
        db.close()
