# Rydr Taxi Booking Backend (FastAPI)

Backend API for the Rydr ride-booking platform supporting Customer, Rider/Driver, and Manager/Admin portals.

## Features & Modules

- **Authentication (`/api/auth/*`, `/api/v1/admin/login`, `/api/drivers/login/`, `/api/v1/rider/login`)**: Separate admin login, plus customer and driver/rider login with email or phone plus password, or the temporary static OTP `0124`; JWT access & refresh tokens, token rotation & revocation logout, forgot/reset password, email & phone verification. The static OTP is for development only and must be replaced before production.
- **Users & Saved Addresses (`/api/users/*`)**: Profile retrieval/update, avatar image upload (`multipart/form-data`), saved addresses CRUD.
- **Locations & Routing (`/api/locations/*`, `/api/routes/*`)**: Nominatim geocoding/autocomplete/reverse-geocode and OSRM road routing returning Leaflet `[lat, lng]` polylines (with offline fallback).
- **Vehicles & Categories (`/api/vehicles/*`)**: Vehicle categories and driver/admin vehicle CRUD.
- **Bookings & Tracking (`/api/bookings/*`)**: Fare estimation with coupons, booking creation, pagination/filtering, full ride lifecycle (`pending -> searching -> accepted -> driver_assigned -> arrived -> in_progress -> completed` / `cancelled`), 4-digit ride OTP validation, live tracking & WebSocket streaming.
- **Drivers & Admin Verification (`/api/drivers/*`, `/api/admin/drivers/*`)**: Driver registration, KYC document uploads (`multipart/form-data`), availability toggle, earnings summary, ride requests, location updates, nearby search, and admin verification.
- **Payments, Notifications, Reviews, Coupons, Support, Admin (`/api/payments/*`, `/api/notifications/*`, `/api/reviews/*`, `/api/coupons/*`, `/api/support/tickets/*`, `/api/admin/*`)**: Wallet/cash/Razorpay payment flows, in-app notifications, driver ratings & reviews, coupon management, support tickets, admin dashboard stats, and platform settings.

## Setup & Run

1. **Create virtual environment & install dependencies**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment**:
   Copy `.env.example` to `.env` and update `DATABASE_URL` and `JWT_SECRET_KEY`.

3. **Run database migrations & seed initial data**:
   ```bash
   alembic upgrade head
   python -m app.db.init_db
   ```

4. **Start the FastAPI server**:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

5. **Open Swagger UI**:
   - Swagger Docs: `http://localhost:8000/docs`
   - OpenAPI Schema: `http://localhost:8000/openapi.json`

## Running Tests

```bash
PYTHONPATH=. pytest
```

## Notes on External Credentials

- **Online Payments**: Wallet and cash payment flows work out of the box. Online card/UPI orders require `PAYMENT_GATEWAY=razorpay`, `RAZORPAY_KEY_ID`, and `RAZORPAY_KEY_SECRET` in `.env`.
- **Email / SMS / Push**: Password reset and verification OTPs are persisted in PostgreSQL (`otps` table). Configure `SMTP_*` variables for email delivery and `FIREBASE_CREDENTIALS_PATH` for push notifications.
