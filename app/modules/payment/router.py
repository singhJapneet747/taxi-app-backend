from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.modules.payment import service as payment_service
from app.modules.payment.schema import (
    CreatePaymentOrderRequest,
    CreatePaymentOrderResponse,
    PaginatedPaymentHistoryResponse,
    PaymentTransactionResponse,
    RefundPaymentRequest,
    VerifyPaymentRequest,
)

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post(
    "/create-order/",
    response_model=CreatePaymentOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a payment order for a booking",
)
@router.post(
    "/create-order",
    response_model=CreatePaymentOrderResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_order(
    payload: CreatePaymentOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await payment_service.create_payment_order(
        db, current_user=current_user, payload=payload
    )


@router.post(
    "/verify/",
    response_model=PaymentTransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify payment and mark booking paid",
)
@router.post(
    "/verify",
    response_model=PaymentTransactionResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def verify_payment(
    payload: VerifyPaymentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return payment_service.verify_payment(
        db, current_user=current_user, payload=payload
    )


@router.get(
    "/history/",
    response_model=PaginatedPaymentHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="List payment transaction history",
)
@router.get(
    "/history",
    response_model=PaginatedPaymentHistoryResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_payment_history(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return payment_service.list_payment_history(
        db,
        current_user=current_user,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )


@router.post(
    "/refund/",
    response_model=PaymentTransactionResponse,
    status_code=status.HTTP_200_OK,
    summary="Refund a completed payment",
)
@router.post(
    "/refund",
    response_model=PaymentTransactionResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def refund_payment(
    payload: RefundPaymentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await payment_service.refund_payment(
        db, current_user=current_user, payload=payload
    )
