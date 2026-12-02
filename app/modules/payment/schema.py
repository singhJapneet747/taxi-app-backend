from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CreatePaymentOrderRequest(BaseModel):
    booking_id: int = Field(..., ge=1)
    amount: Optional[float] = Field(default=None, gt=0)
    method: str = Field(
        default="razorpay",
        description="Payment method: razorpay, card, upi, wallet, or cash",
    )


class CreatePaymentOrderResponse(BaseModel):
    order_id: str
    amount: float
    currency: str = "INR"
    method: str
    gateway: str
    booking_id: int
    key_id: Optional[str] = None
    status: str


class VerifyPaymentRequest(BaseModel):
    booking_id: int = Field(..., ge=1)
    order_id: str = Field(..., min_length=1, max_length=100)
    payment_id: Optional[str] = Field(default=None, max_length=100)
    signature: Optional[str] = Field(default=None, max_length=255)


class RefundPaymentRequest(BaseModel):
    payment_id: str = Field(..., min_length=1, max_length=100, description="Payment transaction ID, order_id, or gateway payment_id")
    reason: Optional[str] = Field(default=None, max_length=500)


class PaymentTransactionResponse(BaseModel):
    id: int
    booking_id: int
    user_id: int
    order_id: str
    payment_id: Optional[str] = None
    amount: float
    currency: str
    method: str
    gateway: str
    status: str
    refund_id: Optional[str] = None
    refund_reason: Optional[str] = None
    refunded_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedPaymentHistoryResponse(BaseModel):
    results: List[PaymentTransactionResponse]
    count: int
