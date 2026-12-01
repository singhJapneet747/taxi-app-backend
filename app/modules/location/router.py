from fastapi import APIRouter, Query, status

from app.modules.location.schema import (
    AutocompleteResponse,
    GeocodeResponse,
    ReverseGeocodeResponse,
)
from app.services.geocoding import geocoding_service

router = APIRouter(prefix="/locations", tags=["Location & Geocoding"])


@router.get(
    "/autocomplete/",
    response_model=AutocompleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Search locations by name and address",
)
@router.get(
    "/autocomplete",
    response_model=AutocompleteResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def autocomplete(
    q: str = Query(..., min_length=1, description="Location search query"),
    limit: int = Query(default=5, ge=1, le=20, description="Max suggestions"),
):
    results = await geocoding_service.autocomplete(query=q, limit=limit)
    return {"results": results}


@router.get(
    "/geocode/",
    response_model=GeocodeResponse,
    status_code=status.HTTP_200_OK,
    summary="Forward geocode an address to coordinates",
)
@router.get(
    "/geocode",
    response_model=GeocodeResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def forward_geocode(
    address: str = Query(..., min_length=1, description="Complete address string"),
):
    result = await geocoding_service.geocode(address=address)
    return result


@router.get(
    "/reverse-geocode/",
    response_model=ReverseGeocodeResponse,
    status_code=status.HTTP_200_OK,
    summary="Reverse geocode coordinates to an address",
)
@router.get(
    "/reverse-geocode",
    response_model=ReverseGeocodeResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def reverse_geocode(
    latitude: float = Query(..., ge=-90.0, le=90.0, description="Latitude"),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="Longitude"),
):
    result = await geocoding_service.reverse_geocode(
        latitude=latitude, longitude=longitude
    )
    return result
