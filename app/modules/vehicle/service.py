from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.models.vehicle import Vehicle
from app.models.vehicle_category import VehicleCategory
from app.modules.vehicle.schema import VehicleCreatePayload, VehicleUpdatePayload


def serialize_category(cat: VehicleCategory) -> Dict[str, Any]:
    return {
        "id": cat.id,
        "slug": cat.slug,
        "name": cat.category_name,
        "category_name": cat.category_name,
        "vehicle_type": cat.vehicle_type,
        "description": cat.description,
        "capacity": cat.seating_capacity,
        "seating_capacity": cat.seating_capacity,
        "base_fare": cat.base_fare,
        "per_km_rate": cat.per_km_rate,
        "per_minute_rate": cat.per_minute_rate,
        "minimum_fare": cat.minimum_fare,
        "icon_url": cat.icon_url,
        "is_active": cat.is_active,
        "created_at": cat.created_at,
    }


def serialize_vehicle(v: Vehicle, category_name: Optional[str] = None) -> Dict[str, Any]:
    cat_name = category_name
    if cat_name is None and v.category is not None:
        cat_name = v.category.category_name
    return {
        "id": v.id,
        "driver_id": v.driver_id,
        "vehicle_type": v.vehicle_type,
        "vehicle_name": v.vehicle_name,
        "category_id": v.category_id,
        "category_name": cat_name,
        "brand": v.brand,
        "model": v.model,
        "color": v.color,
        "registration_number": v.registration_number,
        "seating_capacity": v.seating_capacity,
        "vehicle_image": v.vehicle_image,
        "verification_status": v.verification_status,
        "is_active": v.is_active,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    }


def list_categories(db: Session, active_only: bool = True) -> List[Dict[str, Any]]:
    query = select(VehicleCategory)
    if active_only:
        query = query.where(VehicleCategory.is_active.is_(True))
    query = query.order_by(VehicleCategory.id.asc())
    return [serialize_category(c) for c in db.scalars(query).all()]


def list_vehicles(
    db: Session,
    *,
    current_user: User,
    driver_id: Optional[int] = None,
    category_id: Optional[int] = None,
    is_active: Optional[bool] = None,
) -> List[Dict[str, Any]]:
    query = select(Vehicle)
    if int(current_user.role) != int(UserRole.ADMIN):
        query = query.where(Vehicle.driver_id == current_user.id)
    elif driver_id is not None:
        query = query.where(Vehicle.driver_id == driver_id)

    if category_id is not None:
        query = query.where(Vehicle.category_id == category_id)
    if is_active is not None:
        query = query.where(Vehicle.is_active == is_active)

    query = query.order_by(Vehicle.id.desc())
    vehicles = db.scalars(query).all()
    return [serialize_vehicle(v) for v in vehicles]


def create_vehicle(
    db: Session,
    *,
    current_user: User,
    payload: VehicleCreatePayload,
) -> Dict[str, Any]:
    category = db.get(VehicleCategory, payload.category_id)
    if not category or not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle category not found",
        )

    vehicle_type = payload.vehicle_type if payload.vehicle_type is not None else category.vehicle_type
    if vehicle_type != category.vehicle_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected category does not match vehicle_type",
        )

    target_driver_id = current_user.id
    if int(current_user.role) == int(UserRole.ADMIN) and payload.driver_id is not None:
        driver = db.get(User, payload.driver_id)
        if not driver or int(driver.role) != int(UserRole.RIDER):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target driver not found",
            )
        target_driver_id = driver.id

    reg_number = payload.registration_number.strip().upper()
    existing = db.scalar(
        select(Vehicle.id).where(Vehicle.registration_number == reg_number)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vehicle registration number already exists",
        )

    vehicle = Vehicle(
        driver_id=target_driver_id,
        vehicle_type=vehicle_type,
        vehicle_name=(payload.vehicle_name or f"{payload.brand} {payload.model}").strip(),
        category_id=category.id,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        color=payload.color.strip(),
        registration_number=reg_number,
        seating_capacity=payload.seating_capacity or category.seating_capacity,
        is_active=payload.is_active,
    )
    db.add(vehicle)

    # Sync primary vehicle info on driver profile if unset
    owner = db.get(User, target_driver_id)
    if owner and not owner.vehicle_model:
        owner.vehicle_model = f"{vehicle.brand} {vehicle.model}"
        owner.vehicle_plate = vehicle.registration_number

    db.commit()
    db.refresh(vehicle)
    return serialize_vehicle(vehicle, category_name=category.category_name)


def update_vehicle(
    db: Session,
    *,
    vehicle_id: int,
    current_user: User,
    payload: VehicleUpdatePayload,
) -> Dict[str, Any]:
    vehicle = db.get(Vehicle, vehicle_id)
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )

    if int(current_user.role) != int(UserRole.ADMIN) and vehicle.driver_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this vehicle",
        )

    if payload.category_id is not None:
        category = db.get(VehicleCategory, payload.category_id)
        if not category or not category.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vehicle category not found",
            )
        vehicle.category_id = category.id
        if payload.vehicle_type is None:
            vehicle.vehicle_type = category.vehicle_type

    if payload.vehicle_type is not None:
        vehicle.vehicle_type = payload.vehicle_type
    if payload.vehicle_name is not None:
        vehicle.vehicle_name = payload.vehicle_name.strip()
    if payload.brand is not None:
        vehicle.brand = payload.brand.strip()
    if payload.model is not None:
        vehicle.model = payload.model.strip()
    if payload.color is not None:
        vehicle.color = payload.color.strip()
    if payload.registration_number is not None:
        reg_number = payload.registration_number.strip().upper()
        conflict = db.scalar(
            select(Vehicle.id).where(
                Vehicle.registration_number == reg_number,
                Vehicle.id != vehicle.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Vehicle registration number already exists",
            )
        vehicle.registration_number = reg_number
    if payload.seating_capacity is not None:
        vehicle.seating_capacity = payload.seating_capacity
    if payload.is_active is not None:
        vehicle.is_active = payload.is_active
    if payload.verification_status is not None:
        if int(current_user.role) != int(UserRole.ADMIN):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can update vehicle verification status",
            )
        vehicle.verification_status = payload.verification_status

    db.commit()
    db.refresh(vehicle)
    return serialize_vehicle(vehicle)


def delete_vehicle(
    db: Session,
    *,
    vehicle_id: int,
    current_user: User,
) -> None:
    vehicle = db.get(Vehicle, vehicle_id)
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )

    if int(current_user.role) != int(UserRole.ADMIN) and vehicle.driver_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this vehicle",
        )

    db.delete(vehicle)
    db.commit()
