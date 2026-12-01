from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET_KEY: str = "dev-secret-key-change-in-production"

    # Geocoding settings
    GEOCODING_PROVIDER: str = "nominatim"
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"
    NOMINATIM_USER_AGENT: str = "TaxiApp/1.0 (contact@taxiapp.local)"

    # Routing settings
    ROUTING_PROVIDER: str = "osrm"
    OSRM_BASE_URL: str = "https://router.project-osrm.org"

    # Cache & Rate limits
    GEOCODING_CACHE_TTL: int = 86400  # 24 hours
    ROUTING_CACHE_TTL: int = 3600      # 1 hour

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
