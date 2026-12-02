from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class SupportTicketCreateRequest(BaseModel):
    subject: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=5, max_length=3000)
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    booking_id: Optional[int] = Field(default=None, ge=1)


class SupportTicketResponse(BaseModel):
    id: int
    user_id: int
    booking_id: Optional[int] = None
    subject: str
    description: str
    priority: str
    status: str
    admin_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedSupportTicketsResponse(BaseModel):
    results: List[SupportTicketResponse]
    count: int
