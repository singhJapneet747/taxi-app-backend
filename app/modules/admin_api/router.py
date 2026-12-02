from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models.user import User
from app.modules.admin_api import service as admin_api_service
from app.modules.admin_api.schema import (
    AdminDashboardStatsResponse,
    AdminDriverVerifyRequest,
    PaginatedAdminBookingsResponse,
    PaginatedAdminCustomersResponse,
    PaginatedAdminDriversResponse,
    PlatformSettingsResponse,
    PlatformSettingsUpdateRequest,
)
from app.modules.driver.schema import DriverProfileResponse

router = APIRouter(prefix="/admin", tags=["Admin Management"])


@router.get(
    "/drivers/",
    response_model=PaginatedAdminDriversResponse,
    status_code=status.HTTP_200_OK,
    summary="List drivers with search, status filter, and pagination",
)
@router.get(
    "/drivers",
    response_model=PaginatedAdminDriversResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_drivers(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.list_drivers(
        db,
        search=search,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )


@router.patch(
    "/drivers/{driver_id}/verify/",
    response_model=DriverProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve or reject a driver account",
)
@router.patch(
    "/drivers/{driver_id}/verify",
    response_model=DriverProfileResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def verify_driver(
    driver_id: int,
    payload: AdminDriverVerifyRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.verify_driver(
        db, driver_id=driver_id, payload=payload
    )


@router.get(
    "/dashboard/",
    response_model=AdminDashboardStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get admin dashboard statistics",
)
@router.get(
    "/dashboard",
    response_model=AdminDashboardStatsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_dashboard(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.get_dashboard_stats(db, current_admin)


@router.get(
    "/customers/",
    response_model=PaginatedAdminCustomersResponse,
    status_code=status.HTTP_200_OK,
    summary="List customers with search and pagination",
)
@router.get(
    "/customers",
    response_model=PaginatedAdminCustomersResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_customers(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.list_customers(
        db,
        search=search,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )


@router.get(
    "/bookings/",
    response_model=PaginatedAdminBookingsResponse,
    status_code=status.HTTP_200_OK,
    summary="List all bookings for admin",
)
@router.get(
    "/bookings",
    response_model=PaginatedAdminBookingsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_bookings(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.list_all_bookings(
        db,
        admin_user=current_admin,
        search=search,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )


@router.get(
    "/settings/",
    response_model=PlatformSettingsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get platform settings",
)
@router.get(
    "/settings",
    response_model=PlatformSettingsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_settings(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.get_or_create_settings(db)


@router.put(
    "/settings/",
    response_model=PlatformSettingsResponse,
    status_code=status.HTTP_200_OK,
    summary="Update platform settings",
)
@router.put(
    "/settings",
    response_model=PlatformSettingsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_settings(
    payload: PlatformSettingsUpdateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return admin_api_service.update_settings(db, payload)
