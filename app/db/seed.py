import json
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from sqlalchemy import or_, select
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.models.vehicle_category import VehicleCategory
from app.models.coupon import Coupon
from app.models.saved_address import SavedAddress
from app.models.booking import Booking
from app.models.driver_location import DriverLocationLog
from app.core.security import hash_password, create_access_token


def seed_database():
    db = SessionLocal()
    print("=" * 65)
    print("SEEDING POSTGRESQL DATABASE WITH PRODUCTION-READY TEST DATA")
    print("=" * 65)

    try:
        # -------------------------------------------------------------
        # 1. VEHICLE CATEGORIES (sync fare columns on existing categories)
        # -------------------------------------------------------------
        categories_data = [
            {
                "slug": "cat-moto",
                "vehicle_type": 1,
                "category_name": "Bike",
                "description": "Two-wheeler bike rides",
                "base_fare": 25.0,
                "per_km_rate": 7.0,
                "per_minute_rate": 1.0,
                "minimum_fare": 40.0,
                "seating_capacity": 1,
                "is_active": True,
            },
            {
                "slug": "cat-ev",
                "vehicle_type": 3,
                "category_name": "Scooter",
                "description": "Two-wheeler scooter rides",
                "base_fare": 25.0,
                "per_km_rate": 7.0,
                "per_minute_rate": 1.0,
                "minimum_fare": 40.0,
                "seating_capacity": 2,
                "is_active": True,
            },
            {
                "slug": "cat-motorcycle",
                "vehicle_type": 2,
                "category_name": "Motorcycle",
                "description": "Two-wheeler motorcycle rides",
                "base_fare": 25.0,
                "per_km_rate": 7.0,
                "per_minute_rate": 1.0,
                "minimum_fare": 40.0,
                "seating_capacity": 2,
                "is_active": True,
            },
            {
                "slug": "cat-auto",
                "vehicle_type": 4,
                "category_name": "Auto Rickshaw",
                "description": "Quick, economical 3-wheeler rides",
                "base_fare": 30.0,
                "per_km_rate": 8.0,
                "per_minute_rate": 1.0,
                "minimum_fare": 50.0,
                "seating_capacity": 3,
                "is_active": True,
            },
            {
                "slug": "cat-go",
                "vehicle_type": 5,
                "category_name": "Hatchback",
                "description": "Affordable, compact 4-wheeler rides for everyday travel",
                "base_fare": 50.0,
                "per_km_rate": 12.0,
                "per_minute_rate": 1.5,
                "minimum_fare": 80.0,
                "seating_capacity": 4,
                "is_active": True,
            },
            {
                "slug": "cat-prime",
                "vehicle_type": 5,
                "category_name": "Sedan",
                "description": "Spacious sedans with top-rated drivers",
                "base_fare": 80.0,
                "per_km_rate": 16.0,
                "per_minute_rate": 2.0,
                "minimum_fare": 120.0,
                "seating_capacity": 4,
                "is_active": True,
            },
            {
                "slug": "cat-xl",
                "vehicle_type": 5,
                "category_name": "SUV",
                "description": "6-seater premium rides for family and luggage",
                "base_fare": 120.0,
                "per_km_rate": 20.0,
                "per_minute_rate": 2.5,
                "minimum_fare": 180.0,
                "seating_capacity": 6,
                "is_active": True,
            },
        ]

        for cat in categories_data:
            existing = db.execute(
                select(VehicleCategory).where(
                    VehicleCategory.vehicle_type == cat["vehicle_type"],
                    VehicleCategory.category_name == cat["category_name"],
                )
            ).scalar_one_or_none()
            if not existing:
                db.add(VehicleCategory(**cat))
            else:
                for k, v in cat.items():
                    setattr(existing, k, v)
        db.commit()
        print("✓ Vehicle categories synced")

        # -------------------------------------------------------------
        # 2. PROMOTIONAL COUPONS
        # -------------------------------------------------------------
        coupons_data = [
            {
                "code": "WELCOME50",
                "flat_discount": 50.0,
                "discount_percentage": 0.0,
                "max_discount": 50.0,
                "min_order_amount": 100.0,
                "is_active": True,
            },
            {
                "code": "DISCOUNT10",
                "flat_discount": 0.0,
                "discount_percentage": 10.0,
                "max_discount": 100.0,
                "min_order_amount": 50.0,
                "is_active": True,
            },
            {
                "code": "FLAT100",
                "flat_discount": 100.0,
                "discount_percentage": 0.0,
                "max_discount": 100.0,
                "min_order_amount": 250.0,
                "is_active": True,
            },
            {
                "code": "RIDE20",
                "flat_discount": 0.0,
                "discount_percentage": 20.0,
                "max_discount": 60.0,
                "min_order_amount": 80.0,
                "is_active": True,
            },
        ]

        for coup in coupons_data:
            existing_c = db.execute(
                select(Coupon).where(Coupon.code == coup["code"])
            ).scalar_one_or_none()
            if not existing_c:
                db.add(Coupon(**coup))
            else:
                for k, v in coup.items():
                    setattr(existing_c, k, v)
        db.commit()
        print("✓ Coupons seeded (WELCOME50, DISCOUNT10, FLAT100, RIDE20)")

        # -------------------------------------------------------------
        # 3. USERS (ADMIN, CUSTOMERS, DRIVERS)
        # -------------------------------------------------------------
        common_password = hash_password("Password123!")
        now = datetime.now(timezone.utc)

        users_data = [
            # Admin (role 3)
            {
                "first_name": "Admin",
                "last_name": "Portal",
                "email": "admin@taxiapp.com",
                "phone": "9876500000",
                "role": UserRole.ADMIN,
                "is_active": True,
                "is_verified": True,
            },
            # Customers (role 1)
            {
                "first_name": "Rohan",
                "last_name": "Sharma",
                "email": "rohan@taxiapp.com",
                "phone": "9876500001",
                "role": UserRole.CUSTOMER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "wallet_balance": Decimal("500.00"),
            },
            {
                "first_name": "Priya",
                "last_name": "Verma",
                "email": "priya@taxiapp.com",
                "phone": "9876500002",
                "role": UserRole.CUSTOMER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "wallet_balance": Decimal("250.00"),
            },
            {
                "first_name": "Aman",
                "last_name": "Gupta",
                "email": "aman@taxiapp.com",
                "phone": "9876500003",
                "role": UserRole.CUSTOMER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "wallet_balance": Decimal("100.00"),
            },
            # Drivers / Vendors (role 2) with coordinates in Ludhiana
            {
                "first_name": "Harpreet",
                "last_name": "Singh",
                "email": "driver1@taxiapp.com",
                "phone": "9876510001",
                "role": UserRole.RIDER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "is_online": True,
                "current_latitude": 30.9050,
                "current_longitude": 75.8550,
                "last_location_updated_at": now,
                "rating": 4.9,
                "vehicle_model": "Maruti Swift Dzire",
                "vehicle_plate": "PB 10 AB 1234",
            },
            {
                "first_name": "Gurdeep",
                "last_name": "Singh",
                "email": "driver2@taxiapp.com",
                "phone": "9876510002",
                "role": UserRole.RIDER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "is_online": True,
                "current_latitude": 30.8980,
                "current_longitude": 75.8640,
                "last_location_updated_at": now - timedelta(minutes=2),
                "rating": 4.8,
                "vehicle_model": "Hyundai Creta",
                "vehicle_plate": "PB 10 XY 5678",
            },
            {
                "first_name": "Rajesh",
                "last_name": "Kumar",
                "email": "driver3@taxiapp.com",
                "phone": "9876510003",
                "role": UserRole.RIDER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "is_online": True,
                "current_latitude": 30.8870,
                "current_longitude": 75.8360,
                "last_location_updated_at": now - timedelta(minutes=1),
                "rating": 4.95,
                "vehicle_model": "Toyota Innova Crysta",
                "vehicle_plate": "PB 10 CD 9012",
            },
            {
                "first_name": "Balwinder",
                "last_name": "Auto",
                "email": "driver4@taxiapp.com",
                "phone": "9876510004",
                "role": UserRole.RIDER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "is_online": True,
                "current_latitude": 30.9120,
                "current_longitude": 75.8530,
                "last_location_updated_at": now,
                "rating": 4.7,
                "vehicle_model": "Bajaj Compact 4S Auto",
                "vehicle_plate": "PB 10 EF 3456",
            },
            {
                "first_name": "Deepak",
                "last_name": "Sharma",
                "email": "driver5@taxiapp.com",
                "phone": "9876510005",
                "role": UserRole.RIDER,
                "city": "Ludhiana",
                "is_active": True,
                "is_verified": True,
                "is_online": False,  # Offline driver test
                "current_latitude": 30.9010,
                "current_longitude": 75.8070,
                "last_location_updated_at": now - timedelta(hours=5),
                "rating": 4.6,
                "vehicle_model": "Tata Tigor EV",
                "vehicle_plate": "PB 10 GH 7890",
            },
        ]

        seeded_users = {}
        for u in users_data:
            existing_u = db.execute(
                select(User).where(
                    or_(User.email == u["email"], User.phone == u["phone"]),
                    User.role == u["role"],
                )
            ).scalar_one_or_none()
            if not existing_u:
                user_obj = User(
                    hashed_password=common_password,
                    verification_status="approved" if u.get("is_verified") else "pending",
                    **u,
                )
                db.add(user_obj)
                db.flush()
                seeded_users[u["email"]] = user_obj
            else:
                for k, v in u.items():
                    setattr(existing_u, k, v)
                existing_u.verification_status = "approved" if u.get("is_verified") else "pending"
                existing_u.hashed_password = common_password
                db.flush()
                seeded_users[u["email"]] = existing_u
        db.commit()
        print("✓ Users seeded (1 Admin, 3 Customers, 5 Drivers with live coordinates)")

        # -------------------------------------------------------------
        # 4. SAVED ADDRESSES
        # -------------------------------------------------------------
        rohan = seeded_users.get("rohan@taxiapp.com")
        priya = seeded_users.get("priya@taxiapp.com")

        if rohan:
            rohan_addresses = [
                {
                    "user_id": rohan.id,
                    "label": "Home",
                    "address": "Model Town Main Market, Ludhiana, Punjab",
                    "latitude": 30.8870,
                    "longitude": 75.8360,
                },
                {
                    "user_id": rohan.id,
                    "label": "Work",
                    "address": "PAU Campus, Ferozepur Road, Ludhiana, Punjab",
                    "latitude": 30.9010,
                    "longitude": 75.8070,
                },
                {
                    "user_id": rohan.id,
                    "label": "Gym",
                    "address": "Club Road, Civil Lines, Ludhiana, Punjab",
                    "latitude": 30.9080,
                    "longitude": 75.8450,
                },
            ]
            for addr in rohan_addresses:
                exists = db.execute(
                    select(SavedAddress).where(
                        SavedAddress.user_id == addr["user_id"],
                        SavedAddress.label == addr["label"],
                    )
                ).scalar_one_or_none()
                if not exists:
                    db.add(SavedAddress(**addr))

        if priya:
            priya_addresses = [
                {
                    "user_id": priya.id,
                    "label": "Home",
                    "address": "Sarabha Nagar Market, Ludhiana, Punjab",
                    "latitude": 30.8950,
                    "longitude": 75.8150,
                },
                {
                    "user_id": priya.id,
                    "label": "Work",
                    "address": "Ludhiana Railway Station, Punjab",
                    "latitude": 30.9120,
                    "longitude": 75.8530,
                },
            ]
            for addr in priya_addresses:
                exists = db.execute(
                    select(SavedAddress).where(
                        SavedAddress.user_id == addr["user_id"],
                        SavedAddress.label == addr["label"],
                    )
                ).scalar_one_or_none()
                if not exists:
                    db.add(SavedAddress(**addr))

        db.commit()
        print("✓ Saved addresses seeded for customers")

        # -------------------------------------------------------------
        # 5. SAMPLE ACTIVE & COMPLETED BOOKINGS
        # -------------------------------------------------------------
        driver1 = seeded_users.get("driver1@taxiapp.com")
        driver2 = seeded_users.get("driver2@taxiapp.com")
        sample_polyline = json.dumps([
            [30.9010, 75.8573],
            [30.9035, 75.8562],
            [30.9070, 75.8545],
            [30.9120, 75.8530],
        ])

        if rohan and driver1:
            existing_b = db.execute(
                select(Booking).where(
                    Booking.customer_id == rohan.id,
                    Booking.status == "driver_assigned",
                )
            ).scalar_one_or_none()
            if not existing_b:
                b1 = Booking(
                    customer_id=rohan.id,
                    driver_id=driver1.id,
                    vehicle_category_id=1,
                    pickup_address="Ghanta Ghar, Ludhiana, Punjab",
                    pickup_latitude=30.9085,
                    pickup_longitude=75.8560,
                    dropoff_address="Ludhiana Railway Station, Punjab",
                    dropoff_latitude=30.9120,
                    dropoff_longitude=75.8530,
                    distance_km=1.8,
                    duration_minutes=7,
                    base_fare=50.0,
                    additional_charges=3.58,
                    discount=0.0,
                    final_fare=80.0,
                    coupon_code=None,
                    status="driver_assigned",
                    route_polyline=sample_polyline,
                )
                db.add(b1)

        if priya and driver2:
            existing_b2 = db.execute(
                select(Booking).where(
                    Booking.customer_id == priya.id,
                    Booking.status == "completed",
                )
            ).scalar_one_or_none()
            if not existing_b2:
                b2 = Booking(
                    customer_id=priya.id,
                    driver_id=driver2.id,
                    vehicle_category_id=2,
                    pickup_address="Model Town, Ludhiana",
                    pickup_latitude=30.8870,
                    pickup_longitude=75.8360,
                    dropoff_address="Amar Shaheed Sukhdev Bus Stand, Ludhiana",
                    dropoff_latitude=30.8980,
                    dropoff_longitude=75.8640,
                    distance_km=3.9,
                    duration_minutes=14,
                    base_fare=80.0,
                    additional_charges=8.50,
                    discount=50.0,
                    final_fare=120.90,
                    coupon_code="WELCOME50",
                    status="completed",
                    route_polyline=sample_polyline,
                )
                db.add(b2)

        db.commit()
        print("✓ Sample bookings seeded (Active 'driver_assigned' and 'completed')")

        # -------------------------------------------------------------
        # 6. DRIVER LOCATION LOGS
        # -------------------------------------------------------------
        if driver1:
            for i in range(3):
                log = DriverLocationLog(
                    driver_id=driver1.id,
                    latitude=30.9050 + (i * 0.001),
                    longitude=75.8550 + (i * 0.001),
                    recorded_at=now - timedelta(minutes=(3 - i)),
                )
                db.add(log)
        db.commit()
        print("✓ Driver location audit trail seeded")

        # -------------------------------------------------------------
        # 7. PRINT CREDENTIALS & ACCESS TOKENS SUMMARY
        # -------------------------------------------------------------
        print("\n" + "=" * 65)
        print("SEEDING COMPLETED SUCCESSFULLY! CREDENTIALS SUMMARY:")
        print("=" * 65)
        print(f"{'Role':<12} | {'Email':<24} | {'Password':<15} | {'Details'}")
        print("-" * 65)
        for u in users_data:
            role_name = (
                "Admin"
                if u["role"] == UserRole.ADMIN
                else "Driver"
                if u["role"] == UserRole.RIDER
                else "Customer"
            )
            extra = u.get("vehicle_model") or u.get("city") or ""
            print(f"{role_name:<12} | {u['email']:<24} | {'Password123!':<15} | {extra}")

        print("=" * 65)
        # Pre-generate sample customer and driver tokens
        customer = seeded_users["rohan@taxiapp.com"]
        driver = seeded_users["driver1@taxiapp.com"]
        cust_token = create_access_token({"sub": str(customer.id), "role": int(customer.role)})
        driver_token = create_access_token({"sub": str(driver.id), "role": int(driver.role)})

        print("\nSample JWT Tokens for Postman / Testing:")
        print(f"Customer Token (Rohan): Bearer {cust_token}")
        print(f"Driver Token (Harpreet): Bearer {driver_token}\n")

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
