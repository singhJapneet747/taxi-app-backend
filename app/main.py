from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.exception_handlers import register_exception_handlers

from app.modules.address.router import router as address_router
from app.modules.admin.router.admin_router import router as admin_router
from app.modules.booking.router import router as booking_router
from app.modules.customer.router.customer_router import router as customer_router
from app.modules.driver.router import router as driver_router
from app.modules.location.router import router as location_router
from app.modules.rider.router.rider_router import router as rider_router
from app.modules.route.router import router as route_router


app = FastAPI(
    title="Taxi Booking API",
    description="Taxi Booking Application Backend with Leaflet & React-Leaflet Map Integration",
    version="1.0.0",
)

# Enable CORS for React / React-Leaflet / Vite / Mobile frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:3001",
    ],
    allow_origin_regex=r"^https?://.*$",  # Matches any HTTP/HTTPS origin (localhost, LAN IP, deployed)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

register_exception_handlers(app)

Path("uploads").mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Existing module routers
app.include_router(customer_router, prefix="/api/v1")
app.include_router(rider_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")

# Map & Location Integration Routers (mounted under both /api and /api/v1)
for prefix in ("/api", "/api/v1"):
    app.include_router(location_router, prefix=prefix)
    app.include_router(route_router, prefix=prefix)
    app.include_router(address_router, prefix=prefix)
    app.include_router(booking_router, prefix=prefix)
    app.include_router(driver_router, prefix=prefix)


@app.get("/")
def root():
    return {
        "message": "Taxi Booking API is running",
        "apps": ["rider", "customer", "admin"],
        "modules": ["locations", "routes", "users/addresses", "bookings", "drivers", "rider"],
    }
