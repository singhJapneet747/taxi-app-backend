from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.saved_address import SavedAddress
from app.models.user import User
from app.modules.address.schema import AddressCreateRequest
from app.services.geo_utils import validate_coordinates


def list_user_addresses(db: Session, user_id: int) -> List[SavedAddress]:
    """Retrieve all saved addresses belonging to the authenticated user."""
    stmt = (
        select(SavedAddress)
        .where(SavedAddress.user_id == user_id)
        .order_by(SavedAddress.id.desc())
    )
    return list(db.scalars(stmt).all())


def create_user_address(
    db: Session, user: User, payload: AddressCreateRequest
) -> SavedAddress:
    """Create a new saved address for the authenticated user."""
    validate_coordinates(payload.latitude, payload.longitude)

    address = SavedAddress(
        user_id=user.id,
        label=payload.label.strip(),
        address=payload.address.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    db.add(address)
    db.commit()
    db.refresh(address)
    return address


def delete_user_address(db: Session, user_id: int, address_id: int) -> bool:
    """Delete a saved address ensuring ownership validation."""
    address = db.get(SavedAddress, address_id)
    if not address:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Address not found",
        )
    if address.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this address",
        )

    db.delete(address)
    db.commit()
    return True
