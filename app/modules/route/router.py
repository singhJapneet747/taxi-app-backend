from typing import List, Union
from fastapi import APIRouter, Query, status

from app.modules.route.schema import (
    AlternativeRouteOption,
    AlternativeRoutesResponse,
    RouteCalculationRequest,
    RouteCalculationResponse,
)
from app.services.routing import routing_service

router = APIRouter(prefix="/routes", tags=["Route Calculation"])


@router.post(
    "/calculate/",
    response_model=RouteCalculationResponse,
    status_code=status.HTTP_200_OK,
    summary="Calculate road route and polyline geometry",
)
@router.post(
    "/calculate",
    response_model=RouteCalculationResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def calculate_route(payload: RouteCalculationRequest):
    result = await routing_service.calculate_route(
        pickup_lat=payload.pickup_latitude,
        pickup_lon=payload.pickup_longitude,
        dropoff_lat=payload.dropoff_latitude,
        dropoff_lon=payload.dropoff_longitude,
    )
    return result


@router.get(
    "/alternatives/",
    response_model=List[AlternativeRouteOption],
    status_code=status.HTTP_200_OK,
    summary="Get alternative route options",
)
@router.get(
    "/alternatives",
    response_model=List[AlternativeRouteOption],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def get_alternative_routes(
    pickup_latitude: float = Query(..., ge=-90.0, le=90.0),
    pickup_longitude: float = Query(..., ge=-180.0, le=180.0),
    dropoff_latitude: float = Query(..., ge=-90.0, le=90.0),
    dropoff_longitude: float = Query(..., ge=-180.0, le=180.0),
):
    routes = await routing_service.get_alternative_routes(
        pickup_lat=pickup_latitude,
        pickup_lon=pickup_longitude,
        dropoff_lat=dropoff_latitude,
        dropoff_lon=dropoff_longitude,
    )
    return routes
