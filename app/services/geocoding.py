import asyncio
import logging
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings
from app.services.cache import geocoding_cache
from app.services.geo_utils import validate_coordinates

logger = logging.getLogger(__name__)

FALLBACK_LOCATIONS = [
    {
        "place_id": "ludhiana_station",
        "name": "Railway Station",
        "formatted_address": "Railway Station, Ludhiana, Punjab, India",
        "latitude": 30.9120,
        "longitude": 75.8530,
        "city": "Ludhiana",
        "state": "Punjab",
        "country": "India",
        "postal_code": "141008",
    },
    {
        "place_id": "ludhiana_bus_stand",
        "name": "Bus Stand",
        "formatted_address": "Amar Shaheed Sukhdev ISBT, Ludhiana, Punjab, India",
        "latitude": 30.8980,
        "longitude": 75.8640,
        "city": "Ludhiana",
        "state": "Punjab",
        "country": "India",
        "postal_code": "141001",
    },
    {
        "place_id": "ludhiana_clock_tower",
        "name": "Clock Tower (Ghanta Ghar)",
        "formatted_address": "Clock Tower, Old Ludhiana, Punjab, India",
        "latitude": 30.9085,
        "longitude": 75.8560,
        "city": "Ludhiana",
        "state": "Punjab",
        "country": "India",
        "postal_code": "141008",
    },
    {
        "place_id": "ludhiana_model_town",
        "name": "Model Town",
        "formatted_address": "Model Town, Ludhiana, Punjab, India",
        "latitude": 30.8870,
        "longitude": 75.8360,
        "city": "Ludhiana",
        "state": "Punjab",
        "country": "India",
        "postal_code": "141002",
    },
    {
        "place_id": "ludhiana_pau",
        "name": "Punjab Agricultural University (PAU)",
        "formatted_address": "PAU Campus, Ferozepur Road, Ludhiana, Punjab, India",
        "latitude": 30.9010,
        "longitude": 75.8070,
        "city": "Ludhiana",
        "state": "Punjab",
        "country": "India",
        "postal_code": "141004",
    },
    {
        "place_id": "delhi_airport",
        "name": "Indira Gandhi International Airport (DEL)",
        "formatted_address": "New Delhi, Delhi, India",
        "latitude": 28.5562,
        "longitude": 77.1000,
        "city": "New Delhi",
        "state": "Delhi",
        "country": "India",
        "postal_code": "110037",
    },
]


class GeocodingService:
    def __init__(self):
        self.provider = settings.GEOCODING_PROVIDER
        self.base_url = settings.NOMINATIM_BASE_URL.rstrip("/")
        self.user_agent = settings.NOMINATIM_USER_AGENT

    async def autocomplete(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search locations by name and address for place autocomplete."""
        cleaned_query = query.strip()
        if not cleaned_query:
            return []

        cache_key = f"autocomplete:{cleaned_query.lower()}:{limit}"
        cached = geocoding_cache.get(cache_key)
        if cached is not None:
            return cached

        results: List[Dict[str, Any]] = []

        if settings.GEOCODING_PROVIDER not in ["mock", "offline", "local"]:
            try:
                url = f"{self.base_url}/search"
                headers = {"User-Agent": self.user_agent}
                params = {
                    "q": cleaned_query,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "limit": limit,
                }
                async with httpx.AsyncClient() as client:
                    resp = await asyncio.wait_for(
                        client.get(url, params=params, headers=headers), timeout=2.0
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        for item in data:
                            display_name = item.get("display_name", "")
                            name = item.get("name") or display_name.split(",")[0]
                            results.append(
                                {
                                    "place_id": str(item.get("place_id", "")),
                                    "name": name,
                                    "formatted_address": display_name,
                                    "latitude": float(item.get("lat", 0.0)),
                                    "longitude": float(item.get("lon", 0.0)),
                                }
                            )
            except Exception as e:
                logger.warning("Geocoding autocomplete external call failed: %s", e)

        if not results:
            q_lower = cleaned_query.lower()
            for loc in FALLBACK_LOCATIONS:
                if (
                    q_lower in loc["name"].lower()
                    or q_lower in loc["formatted_address"].lower()
                    or q_lower in loc["city"].lower()
                ):
                    results.append(
                        {
                            "place_id": loc["place_id"],
                            "name": loc["name"],
                            "formatted_address": loc["formatted_address"],
                            "latitude": loc["latitude"],
                            "longitude": loc["longitude"],
                        }
                    )
            if not results:
                results.append(
                    {
                        "place_id": f"gen_{hash(cleaned_query) % 100000}",
                        "name": cleaned_query.title(),
                        "formatted_address": f"{cleaned_query.title()}, Punjab, India",
                        "latitude": 30.9010 + ((hash(cleaned_query) % 50) * 0.001),
                        "longitude": 75.8573 + (((hash(cleaned_query) // 50) % 50) * 0.001),
                    }
                )

        geocoding_cache.set(cache_key, results, ttl=settings.GEOCODING_CACHE_TTL)
        return results

    async def geocode(self, address: str) -> Dict[str, Any]:
        """Convert a complete address into geographical coordinates."""
        cleaned_address = address.strip()
        cache_key = f"geocode:{cleaned_address.lower()}"
        cached = geocoding_cache.get(cache_key)
        if cached is not None:
            return cached

        result: Optional[Dict[str, Any]] = None

        if settings.GEOCODING_PROVIDER not in ["mock", "offline", "local"]:
            try:
                url = f"{self.base_url}/search"
                headers = {"User-Agent": self.user_agent}
                params = {
                    "q": cleaned_address,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "limit": 1,
                }
                async with httpx.AsyncClient() as client:
                    resp = await asyncio.wait_for(
                        client.get(url, params=params, headers=headers), timeout=2.0
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        if data:
                            item = data[0]
                            result = {
                                "address": item.get("display_name", cleaned_address),
                                "latitude": float(item.get("lat")),
                                "longitude": float(item.get("lon")),
                                "place_id": str(item.get("place_id", "")),
                            }
            except Exception as e:
                logger.warning("Geocoding forward lookup external call failed: %s", e)

        if not result:
            addr_lower = cleaned_address.lower()
            for loc in FALLBACK_LOCATIONS:
                if (
                    addr_lower in loc["formatted_address"].lower()
                    or addr_lower in loc["name"].lower()
                ):
                    result = {
                        "address": loc["formatted_address"],
                        "latitude": loc["latitude"],
                        "longitude": loc["longitude"],
                        "place_id": loc["place_id"],
                    }
                    break
            if not result:
                result = {
                    "address": cleaned_address,
                    "latitude": 30.9010,
                    "longitude": 75.8573,
                    "place_id": "fallback_coord",
                }

        geocoding_cache.set(cache_key, result, ttl=settings.GEOCODING_CACHE_TTL)
        return result

    async def reverse_geocode(self, latitude: float, longitude: float) -> Dict[str, Any]:
        """Convert latitude and longitude into a readable address."""
        validate_coordinates(latitude, longitude)
        cache_key = f"reverse:{round(latitude, 4)}:{round(longitude, 4)}"
        cached = geocoding_cache.get(cache_key)
        if cached is not None:
            return cached

        result: Optional[Dict[str, Any]] = None

        if settings.GEOCODING_PROVIDER not in ["mock", "offline", "local"]:
            try:
                url = f"{self.base_url}/reverse"
                headers = {"User-Agent": self.user_agent}
                params = {
                    "lat": latitude,
                    "lon": longitude,
                    "format": "jsonv2",
                    "addressdetails": 1,
                }
                async with httpx.AsyncClient() as client:
                    resp = await asyncio.wait_for(
                        client.get(url, params=params, headers=headers), timeout=2.0
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        addr = data.get("address", {})
                        city = (
                            addr.get("city")
                            or addr.get("town")
                            or addr.get("village")
                            or addr.get("county")
                            or "Ludhiana"
                        )
                        state = addr.get("state") or "Punjab"
                        country = addr.get("country") or "India"
                        postal_code = addr.get("postcode")
                        formatted_address = data.get("display_name", f"{city}, {state}, {country}")

                        result = {
                            "formatted_address": formatted_address,
                            "city": city,
                            "state": state,
                            "country": country,
                            "postal_code": postal_code,
                            "latitude": latitude,
                            "longitude": longitude,
                        }
            except Exception as e:
                logger.warning("Geocoding reverse lookup external call failed: %s", e)

        if not result:
            result = {
                "formatted_address": "Near Landmark, Ludhiana, Punjab, India",
                "city": "Ludhiana",
                "state": "Punjab",
                "country": "India",
                "postal_code": "141001",
                "latitude": latitude,
                "longitude": longitude,
            }

        geocoding_cache.set(cache_key, result, ttl=settings.GEOCODING_CACHE_TTL)
        return result


geocoding_service = GeocodingService()
