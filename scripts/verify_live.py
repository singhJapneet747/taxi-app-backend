from fastapi.testclient import TestClient
from app.main import app
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.core.security import hash_password, create_access_token

def test_live_integration():
    db = SessionLocal()
    try:
        # Create test customer in real db
        test_email = "test_map_customer@example.com"
        customer = db.query(User).filter_by(email=test_email).first()
        if not customer:
            customer = User(
                first_name="LiveTest",
                last_name="Customer",
                email=test_email,
                phone="9876599999",
                hashed_password=hash_password("Pass123!"),
                role=UserRole.CUSTOMER,
                is_active=True,
            )
            db.add(customer)
            db.commit()
            db.refresh(customer)

        token = create_access_token(data={"sub": str(customer.id), "role": int(customer.role)})
        client = TestClient(app)

        # 1. Autocomplete
        res = client.get("/api/locations/autocomplete/?q=Railway Station")
        assert res.status_code == 200, res.text
        print("✓ 1. Autocomplete OK:", len(res.json()["results"]), "results found")

        # 2. Geocode
        res = client.get("/api/locations/geocode/?address=Railway Station")
        assert res.status_code == 200, res.text
        print("✓ 2. Geocode OK:", res.json()["address"])

        # 3. Reverse Geocode
        res = client.get("/api/locations/reverse-geocode/?latitude=30.9010&longitude=75.8573")
        assert res.status_code == 200, res.text
        print("✓ 3. Reverse Geocode OK:", res.json()["city"])

        # 4. Route calculate
        res = client.post("/api/routes/calculate/", json={
            "pickup_latitude": 30.9010,
            "pickup_longitude": 75.8573,
            "dropoff_latitude": 30.9120,
            "dropoff_longitude": 75.8530
        })
        assert res.status_code == 200, res.text
        data = res.json()
        print("✓ 4. Route calculate OK: distance_km =", data["distance_km"], "polyline points =", len(data["polyline"]))

        # 5. Saved Address
        headers = {"Authorization": f"Bearer {token}"}
        res = client.post("/api/users/addresses/", json={
            "label": "Office",
            "address": "Ludhiana IT Park",
            "latitude": 30.9020,
            "longitude": 75.8540
        }, headers=headers)
        assert res.status_code == 201, res.text
        addr_id = res.json()["id"]
        print("✓ 5. Saved Address Created in Postgres ID:", addr_id)

        # Clean up saved address
        del_res = client.delete(f"/api/users/addresses/{addr_id}/", headers=headers)
        assert del_res.status_code == 200, del_res.text
        print("✓ 5. Saved Address Deleted OK")

        # 6. Fare Estimate
        res = client.post("/api/bookings/estimate/", json={
            "pickup_latitude": 30.9010,
            "pickup_longitude": 75.8573,
            "dropoff_latitude": 30.9120,
            "dropoff_longitude": 75.8530,
            "vehicle_category_id": 1
        })
        assert res.status_code == 200, res.text
        print("✓ 6. Fare Estimate OK: Final fare =", res.json()["final_fare"])

        # 7. Create Booking
        res = client.post("/api/bookings/", json={
            "pickup_address": "Station",
            "pickup_latitude": 30.9010,
            "pickup_longitude": 75.8573,
            "dropoff_address": "Bus Stand",
            "dropoff_latitude": 30.9120,
            "dropoff_longitude": 75.8530,
            "vehicle_category_id": 1
        }, headers=headers)
        assert res.status_code == 201, res.text
        b_id = res.json()["id"]
        print("✓ 7. Booking Created in Postgres ID:", b_id)

        # 8. Track Booking
        res = client.get(f"/api/bookings/{b_id}/track/", headers=headers)
        assert res.status_code == 200, res.text
        print("✓ 8. Booking Track OK:", res.json()["booking"]["status"])

        print("\nALL POSTGRES LIVE INTEGRATION TESTS PASSED SUCCESSFULLY!")
    finally:
        db.close()

if __name__ == "__main__":
    test_live_integration()
