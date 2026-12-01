from typing import List, Optional
from pydantic import BaseModel, Field


class AutocompleteResult(BaseModel):
    place_id: str
    name: str
    formatted_address: str
    latitude: float
    longitude: float


class AutocompleteResponse(BaseModel):
    results: List[AutocompleteResult]


class GeocodeResponse(BaseModel):
    address: str
    latitude: float
    longitude: float
    place_id: Optional[str] = None


class ReverseGeocodeResponse(BaseModel):
    formatted_address: str
    city: str
    state: str
    country: str
    postal_code: Optional[str] = None
    latitude: float
    longitude: float
