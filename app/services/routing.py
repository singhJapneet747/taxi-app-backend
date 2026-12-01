import asyncio
import logging
from typing import Any, Dict, List, Optional
import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.services.cache import routing_cache
from app.services.geo_utils import (
    estimate_road_distance_and_duration,
    generate_interpolated_polyline,
    validate_coordinates,
)

logger = logging.getLogger(__name__)


class RoutingService:
    def __init__(self):
        self.provider = settings.ROUTING_PROVIDER
        self.base_url = settings.OSRM_BASE_URL.rstrip("/")

    async def calculate_route(
        self,
        pickup_lat: float,
        pickup_lon: float,
        dropoff_lat: float,
        dropoff_lon: float,
    ) -> Dict[str, Any]:
        """Calculate road route between pickup and dropoff points."""
        validate_coordinates(pickup_lat, pickup_lon, field_prefix="pickup")
        validate_coordinates(dropoff_lat, dropoff_lon, field_prefix="dropoff")

        # Check for identical coordinates
        if round(pickup_lat, 5) == round(dropoff_lat, 5) and round(pickup_lon, 5) == round(dropoff_lon, 5):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Pickup and dropoff coordinates cannot be identical",
            )

        cache_key = f"route:{round(pickup_lat, 4)}:{round(pickup_lon, 4)}:{round(dropoff_lat, 4)}:{round(dropoff_lon, 4)}"
        cached = routing_cache.get(cache_key)
        if cached is not None:
            return cached

        route_result: Optional[Dict[str, Any]] = None

        if settings.ROUTING_PROVIDER not in ["mock", "offline", "local"]:
            try:
                coords = f"{pickup_lon},{pickup_lat};{dropoff_lon},{dropoff_lat}"
                url = f"{self.base_url}/route/v1/driving/{coords}"
                params = {
                    "overview": "full",
                    "geometries": "geojson",
                    "steps": "true",
                    "alternatives": "false",
                }
                async with httpx.AsyncClient() as client:
                    resp = await asyncio.wait_for(
                        client.get(url, params=params), timeout=2.0
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        if data.get("code") == "Ok" and data.get("routes"):
                            best_route = data["routes"][0]
                            dist_meters = int(round(best_route["distance"]))
                            dist_km = round(dist_meters / 1000.0, 2)
                            dur_seconds = int(round(best_route["duration"]))
                            dur_minutes = max(1, int(round(dur_seconds / 60.0)))

                            # Convert OSRM GeoJSON [lon, lat] -> Leaflet [lat, lon]
                            raw_coords = best_route["geometry"]["coordinates"]
                            polyline = [[round(pt[1], 6), round(pt[0], 6)] for pt in raw_coords]

                            route_result = {
                                "distance_km": dist_km,
                                "duration_minutes": dur_minutes,
                                "distance_meters": dist_meters,
                                "duration_seconds": dur_seconds,
                                "polyline": polyline,
                                "provider": settings.ROUTING_PROVIDER,
                            }
                        elif data.get("code") == "NoRoute":
                            raise HTTPException(
                                status_code=status.HTTP_404_NOT_FOUND,
                                detail="No road route found between the specified coordinates",
                            )
            except HTTPException:
                raise
            except Exception as e:
                logger.warning("OSRM routing call failed or unreachable: %s", e)

        if not route_result:
            # Fallback realistic calculation
            dist_km, dur_minutes, dist_meters, dur_seconds = estimate_road_distance_and_duration(
                pickup_lat, pickup_lon, dropoff_lat, dropoff_lon
            )
            polyline = generate_interpolated_polyline(
                pickup_lat, pickup_lon, dropoff_lat, dropoff_lon, num_points=8
            )
            route_result = {
                "distance_km": dist_km,
                "duration_minutes": dur_minutes,
                "distance_meters": dist_meters,
                "duration_seconds": dur_seconds,
                "polyline": polyline,
                "provider": f"{settings.ROUTING_PROVIDER}_engine",
            }

        routing_cache.set(cache_key, route_result, ttl=settings.ROUTING_CACHE_TTL)
        return route_result

    async def get_alternative_routes(
        self,
        pickup_lat: float,
        pickup_lon: float,
        dropoff_lat: float,
        dropoff_lon: float,
    ) -> List[Dict[str, Any]]:
        """Calculate multiple alternative routes between pickup and dropoff."""
        validate_coordinates(pickup_lat, pickup_lon, field_prefix="pickup")
        validate_coordinates(dropoff_lat, dropoff_lon, field_prefix="dropoff")

        if round(pickup_lat, 5) == round(dropoff_lat, 5) and round(pickup_lon, 5) == round(dropoff_lon, 5):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Pickup and dropoff coordinates cannot be identical",
            )

        cache_key = f"alt_routes:{round(pickup_lat, 4)}:{round(pickup_lon, 4)}:{round(dropoff_lat, 4)}:{round(dropoff_lon, 4)}"
        cached = routing_cache.get(cache_key)
        if cached is not None:
            return cached

        routes_list: List[Dict[str, Any]] = []

        if settings.ROUTING_PROVIDER not in ["mock", "offline", "local"]:
            try:
                coords = f"{pickup_lon},{pickup_lat};{dropoff_lon},{dropoff_lat}"
                url = f"{self.base_url}/route/v1/driving/{coords}"
                params = {
                    "overview": "full",
                    "geometries": "geojson",
                    "steps": "true",
                    "alternatives": "true",
                }
                async with httpx.AsyncClient() as client:
                    resp = await asyncio.wait_for(
                        client.get(url, params=params), timeout=2.0
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        if data.get("code") == "Ok" and data.get("routes"):
                            for idx, r in enumerate(data["routes"]):
                                dist_meters = int(round(r["distance"]))
                                dist_km = round(dist_meters / 1000.0, 2)
                                dur_seconds = int(round(r["duration"]))
                                dur_minutes = max(1, int(round(dur_seconds / 60.0)))
                                raw_coords = r["geometry"]["coordinates"]
                                polyline = [[round(pt[1], 6), round(pt[0], 6)] for pt in raw_coords]
                                summary = (
                                    r.get("legs", [{}])[0].get("summary")
                                    or f"Route {idx + 1}"
                                )

                                routes_list.append(
                                    {
                                        "route_id": f"route_{idx + 1}",
                                        "distance_km": dist_km,
                                        "duration_minutes": dur_minutes,
                                        "distance_meters": dist_meters,
                                        "duration_seconds": dur_seconds,
                                        "polyline": polyline,
                                        "summary": summary,
                                    }
                                )
            except Exception as e:
                logger.warning("OSRM alternative routing call failed: %s", e)

        if not routes_list:
            dist_km, dur_minutes, dist_meters, dur_seconds = estimate_road_distance_and_duration(
                pickup_lat, pickup_lon, dropoff_lat, dropoff_lon
            )
            r1_poly = generate_interpolated_polyline(pickup_lat, pickup_lon, dropoff_lat, dropoff_lon, 8)
            routes_list.append(
                {
                    "route_id": "route_1",
                    "distance_km": dist_km,
                    "duration_minutes": dur_minutes,
                    "distance_meters": dist_meters,
                    "duration_seconds": dur_seconds,
                    "polyline": r1_poly,
                    "summary": "Fastest route via Main Highway",
                }
            )
            alt_km = round(dist_km * 1.15, 2)
            alt_minutes = int(round(dur_minutes * 1.2))
            r2_poly = [
                [pt[0] + 0.002, pt[1] - 0.002] if 0 < i < len(r1_poly) - 1 else pt
                for i, pt in enumerate(r1_poly)
            ]
            routes_list.append(
                {
                    "route_id": "route_2",
                    "distance_km": alt_km,
                    "duration_minutes": alt_minutes,
                    "distance_meters": int(alt_km * 1000),
                    "duration_seconds": alt_minutes * 60,
                    "polyline": r2_poly,
                    "summary": "Alternative via Bypass Road",
                }
            )

        routing_cache.set(cache_key, routes_list, ttl=settings.ROUTING_CACHE_TTL)
        return routes_list


routing_service = RoutingService()
