import time
from typing import Any, Optional


class MemoryTTLCache:
    """Thread-safe-like simple in-memory cache with Time-To-Live (TTL)."""

    def __init__(self, default_ttl: int = 3600):
        self._cache: dict[str, tuple[float, Any]] = {}
        self.default_ttl = default_ttl

    def get(self, key: str) -> Optional[Any]:
        if key in self._cache:
            expires_at, val = self._cache[key]
            if time.time() < expires_at:
                return val
            # Expired
            del self._cache[key]
        return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        duration = ttl if ttl is not None else self.default_ttl
        self._cache[key] = (time.time() + duration, value)

    def clear(self) -> None:
        self._cache.clear()


# Global caches
geocoding_cache = MemoryTTLCache(default_ttl=86400)
routing_cache = MemoryTTLCache(default_ttl=3600)
