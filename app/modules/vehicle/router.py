from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_rider_onboarding_or_admin
from app.db.session import get_db
from app.models.user import User
from app.modules.vehicle import service as vehicle_service
from app.modules.vehicle.schema import (
    VehicleCategoryItemResponse,
    VehicleCreatePayload,
    VehicleItemResponse,
    VehicleUpdatePayload,
)

router = APIRouter(prefix="/vehicles", tags=["Vehicles & Categories"])


@router.get(
    "/categories/",
    response_model=List[VehicleCategoryItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List active vehicle categories",
)
@router.get(
    "/categories",
    response_model=List[VehicleCategoryItemResponse],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_vehicle_categories(db: Session = Depends(get_db)):
    return vehicle_service.list_categories(db, active_only=True)


@router.get(
    "/",
    response_model=List[VehicleItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List vehicles (driver's own or all for admin)",
)
@router.get(
    "",
    response_model=List[VehicleItemResponse],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_vehicles(
    driver_id: Optional[int] = Query(default=None, ge=1),
    category_id: Optional[int] = Query(default=None, ge=1),
    is_active: Optional[bool] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding_or_admin),
):
    return vehicle_service.list_vehicles(
        db,
        current_user=current_user,
        driver_id=driver_id,
        category_id=category_id,
        is_active=is_active,
    )


@router.post(
    "/",
    response_model=VehicleItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new vehicle",
)
@router.post(
    "",
    response_model=VehicleItemResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_vehicle(
    payload: VehicleCreatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding_or_admin),
):
    return vehicle_service.create_vehicle(db, current_user=current_user, payload=payload)


@router.put(
    "/{vehicle_id}/",
    response_model=VehicleItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a vehicle",
)
@router.put(
    "/{vehicle_id}",
    response_model=VehicleItemResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding_or_admin),
):
    return vehicle_service.update_vehicle(
        db, vehicle_id=vehicle_id, current_user=current_user, payload=payload
    )


@router.delete(
    "/{vehicle_id}/",
    status_code=status.HTTP_200_OK,
    summary="Delete a vehicle",
)
@router.delete(
    "/{vehicle_id}",
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def delete_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_rider_onboarding_or_admin),
):
    vehicle_service.delete_vehicle(db, vehicle_id=vehicle_id, current_user=current_user)
    return {"message": "Vehicle deleted successfully", "id": vehicle_id}
