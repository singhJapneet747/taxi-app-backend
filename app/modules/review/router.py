from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.booking import Booking
from app.models.review import Review
from app.models.user import User, UserRole
from app.modules.review.schema import (
    PaginatedReviewsResponse,
    ReviewCreateRequest,
    ReviewResponse,
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])


def _parse_booking_id(raw_id: int | str) -> int:
    if isinstance(raw_id, int):
        return raw_id
    cleaned = raw_id.strip().lower()
    if cleaned.startswith("bk-"):
        cleaned = cleaned[3:]
    if not cleaned.isdigit():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid booking_id",
        )
    return int(cleaned)


@router.get(
    "/",
    response_model=PaginatedReviewsResponse,
    status_code=status.HTTP_200_OK,
    summary="List reviews",
)
@router.get(
    "",
    response_model=PaginatedReviewsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_reviews(
    booking_id: Optional[int] = Query(default=None, ge=1),
    driver_id: Optional[int] = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = []
    role = int(current_user.role)
    if role == int(UserRole.CUSTOMER) and driver_id is None and booking_id is None:
        filters.append(Review.reviewer_id == current_user.id)
    elif role == int(UserRole.RIDER):
        filters.append(Review.reviewee_id == current_user.id)

    if booking_id is not None:
        filters.append(Review.booking_id == booking_id)
    if driver_id is not None:
        filters.append(Review.reviewee_id == driver_id)

    total = db.scalar(select(func.count(Review.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = list(
        db.scalars(
            select(Review)
            .where(*filters)
            .order_by(Review.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {"results": items, "count": total}


@router.post(
    "/",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a rating and review for a completed ride",
)
@router.post(
    "",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_review(
    payload: ReviewCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking_id = _parse_booking_id(payload.booking_id)
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.customer_id != current_user.id and int(current_user.role) != int(UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the booking customer can submit a review",
        )

    if booking.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only completed bookings can be reviewed",
        )

    existing = db.execute(
        select(Review).where(
            Review.booking_id == booking.id,
            Review.reviewer_id == current_user.id,
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already reviewed this booking",
        )

    review = Review(
        booking_id=booking.id,
        reviewer_id=current_user.id,
        reviewee_id=booking.driver_id,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment else None,
    )
    db.add(review)
    db.flush()

    if booking.driver_id:
        avg_rating = db.scalar(
            select(func.avg(Review.rating)).where(Review.reviewee_id == booking.driver_id)
        )
        driver = db.get(User, booking.driver_id)
        if driver and avg_rating is not None:
            driver.rating = round(float(avg_rating), 2)

    db.commit()
    db.refresh(review)
    return review
