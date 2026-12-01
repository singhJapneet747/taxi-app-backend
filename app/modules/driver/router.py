from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_driver
from app.models.user import User
from app.modules.driver.schema import (
    DriverLocationUpdateRequest,
    DriverLocationUpdateResponse,
    NearbyDriversResponse,
)
from app.modules.driver import service as driver_service

router = APIRouter(prefix="/drivers", tags=["Driver Location"])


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
