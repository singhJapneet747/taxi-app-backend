from decimal import Decimal
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.file_upload import IMAGE_EXTENSIONS, upload_file
from app.db.session import get_db
from app.models.user import User
from app.modules.auth.schema import AuthUserResponse
from app.modules.auth.service import serialize_auth_user, split_full_name
from app.modules.customer import helper as customer_helper
from app.modules.user.schema import ProfileImageUploadResponse, UserProfileUpdateRequest

router = APIRouter(prefix="/users", tags=["Users & Profile"])


@router.get(
    "/profile/",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get logged-in user's profile",
)
@router.get(
    "/profile",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_profile(current_user: User = Depends(get_current_user)):
    return serialize_auth_user(current_user)


@router.put(
    "/profile/",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update logged-in user's profile",
)
@router.put(
    "/profile",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_profile(
    payload: UserProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name is not None:
        first_name, last_name = split_full_name(payload.full_name)
        current_user.first_name = first_name
        current_user.last_name = last_name
    if payload.first_name is not None:
        current_user.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        current_user.last_name = payload.last_name.strip()
    if payload.phone is not None:
        normalized_phone = customer_helper.normalize_phone(payload.phone)
        if normalized_phone != current_user.phone:
            conflict = db.scalar(
                select(User.id).where(
                    User.phone == normalized_phone,
                    User.role == int(current_user.role),
                    User.id != current_user.id,
                )
            )
            if conflict is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phone number already registered",
                )
            current_user.phone = normalized_phone
    if payload.language is not None:
        current_user.language = payload.language.strip() or None
    if payload.city is not None:
        current_user.city = payload.city.strip() or None
    if payload.latitude is not None:
        current_user.latitude = Decimal(str(payload.latitude))
    if payload.longitude is not None:
        current_user.longitude = Decimal(str(payload.longitude))

    db.commit()
    db.refresh(current_user)
    return serialize_auth_user(current_user)


@router.post(
    "/profile/image/",
    response_model=ProfileImageUploadResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload profile avatar image",
)
@router.post(
    "/profile/image",
    response_model=ProfileImageUploadResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def upload_profile_image(
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    url = upload_file(image, folder="profiles", allowed_extensions=IMAGE_EXTENSIONS)
    current_user.profile_image_url = url
    db.commit()
    db.refresh(current_user)
    return {
        "avatar_url": url,
        "image": url,
        "profile_image_url": url,
    }
