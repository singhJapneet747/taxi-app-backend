from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class AddressCreateRequest(BaseModel):
    label: str = Field(..., min_length=1, max_length=50, examples=["Home", "Work"])
    address: str = Field(..., min_length=1, max_length=500)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class AddressResponse(BaseModel):
    id: int
    user_id: int
    label: str
    address: str
    latitude: float
    longitude: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
