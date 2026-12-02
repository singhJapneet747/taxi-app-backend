from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.coupon import Coupon
from app.models.user import User, UserRole
from app.modules.coupon.schema import (
    CouponCreateRequest,
    CouponResponse,
    PaginatedCouponsResponse,
)

router = APIRouter(prefix="/coupons", tags=["Coupons"])


@router.get(
    "/",
    response_model=PaginatedCouponsResponse,
    status_code=status.HTTP_200_OK,
    summary="List coupons",
)
@router.get(
    "",
    response_model=PaginatedCouponsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_coupons(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = []
    if int(current_user.role) != int(UserRole.ADMIN):
        now = datetime.now(timezone.utc)
        filters.append(Coupon.is_active.is_(True))
        filters.append(or_(Coupon.expires_at.is_(None), Coupon.expires_at > now))

    total = db.scalar(select(func.count(Coupon.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = list(
        db.scalars(
            select(Coupon)
            .where(*filters)
            .order_by(Coupon.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {"results": items, "count": total}


@router.post(
    "/",
    response_model=CouponResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a promotional coupon (admin only)",
)
@router.post(
    "",
    response_model=CouponResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_coupon(
    payload: CouponCreateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    code = payload.code.strip().upper()
    existing = db.scalar(select(Coupon.id).where(Coupon.code == code))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Coupon code already exists",
        )

    if payload.discount_percentage == 0 and payload.flat_discount == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either discount_percentage or flat_discount must be greater than 0",
        )

    coupon = Coupon(
        code=code,
        discount_percentage=payload.discount_percentage,
        flat_discount=payload.flat_discount,
        max_discount=payload.max_discount,
        min_order_amount=payload.min_order_amount,
        usage_limit=payload.usage_limit,
        is_active=payload.is_active,
        expires_at=payload.expires_at,
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return coupon


@router.delete(
    "/{coupon_id}/",
    status_code=status.HTTP_200_OK,
    summary="Delete a coupon (admin only)",
)
@router.delete(
    "/{coupon_id}",
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def delete_coupon(
    coupon_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    coupon = db.get(Coupon, coupon_id)
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")
    db.delete(coupon)
    db.commit()
    return {"message": "Coupon deleted successfully", "id": coupon_id}
