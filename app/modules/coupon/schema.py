from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CouponCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=50)
    discount_percentage: float = Field(default=0.0, ge=0.0, le=100.0)
    flat_discount: float = Field(default=0.0, ge=0.0)
    max_discount: float = Field(default=0.0, ge=0.0)
    min_order_amount: float = Field(default=0.0, ge=0.0)
    usage_limit: Optional[int] = Field(default=None, ge=1)
    is_active: bool = True
    expires_at: Optional[datetime] = None


class CouponResponse(BaseModel):
    id: int
    code: str
    discount_percentage: float
    flat_discount: float
    max_discount: float
    min_order_amount: float
    usage_limit: Optional[int] = None
    used_count: int = 0
    is_active: bool
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedCouponsResponse(BaseModel):
    results: List[CouponResponse]
    count: int
