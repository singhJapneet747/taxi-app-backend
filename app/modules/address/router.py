from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.modules.address.schema import AddressCreateRequest, AddressResponse
from app.modules.address import service as address_service

router = APIRouter(prefix="/users/addresses", tags=["Saved Addresses"])


@router.get(
    "/",
    response_model=List[AddressResponse],
    status_code=status.HTTP_200_OK,
    summary="Get saved addresses for authenticated user",
)
@router.get(
    "",
    response_model=List[AddressResponse],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_saved_addresses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return address_service.list_user_addresses(db, current_user.id)


@router.post(
    "/",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a new address",
)
@router.post(
    "",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def add_saved_address(
    payload: AddressCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return address_service.create_user_address(db, current_user, payload)


@router.delete(
    "/{address_id}/",
    status_code=status.HTTP_200_OK,
    summary="Delete a saved address",
)
@router.delete(
    "/{address_id}",
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def delete_saved_address(
    address_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    address_service.delete_user_address(db, current_user.id, address_id)
    return {"message": "Address deleted successfully", "id": address_id}
