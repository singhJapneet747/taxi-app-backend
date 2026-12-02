from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.booking import Booking
from app.models.support_ticket import SupportTicket
from app.models.user import User, UserRole
from app.modules.support.schema import (
    PaginatedSupportTicketsResponse,
    SupportTicketCreateRequest,
    SupportTicketResponse,
)

router = APIRouter(prefix="/support/tickets", tags=["Support Tickets"])


@router.get(
    "/",
    response_model=PaginatedSupportTicketsResponse,
    status_code=status.HTTP_200_OK,
    summary="List support tickets",
)
@router.get(
    "",
    response_model=PaginatedSupportTicketsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def list_support_tickets(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    filters = []
    if int(current_user.role) != int(UserRole.ADMIN):
        filters.append(SupportTicket.user_id == current_user.id)
    if status_filter and status_filter.strip():
        filters.append(SupportTicket.status == status_filter.strip().lower())
    if priority and priority.strip():
        filters.append(SupportTicket.priority == priority.strip().lower())

    total = db.scalar(select(func.count(SupportTicket.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = list(
        db.scalars(
            select(SupportTicket)
            .where(*filters)
            .order_by(SupportTicket.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {"results": items, "count": total}


@router.post(
    "/",
    response_model=SupportTicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a support ticket",
)
@router.post(
    "",
    response_model=SupportTicketResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_support_ticket(
    payload: SupportTicketCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.booking_id is not None:
        booking = db.get(Booking, payload.booking_id)
        if not booking:
            raise HTTPException(status_code=404, detail="Referenced booking not found")
        if (
            int(current_user.role) != int(UserRole.ADMIN)
            and booking.customer_id != current_user.id
            and booking.driver_id != current_user.id
        ):
            raise HTTPException(status_code=403, detail="Not authorized to reference this booking")

    ticket = SupportTicket(
        user_id=current_user.id,
        booking_id=payload.booking_id,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket
