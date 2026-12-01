import pytest
from fastapi.testclient import TestClient


def test_fare_estimate_standard(client: TestClient):
    payload = {
        "pickup_latitude": 30.9010,
        "pickup_longitude": 75.8573,
        "dropoff_latitude": 30.9120,
        "dropoff_longitude": 75.8530,
        "vehicle_category_id": 1,
        "coupon_code": None,
    }
    response = client.post("/api/bookings/estimate/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "distance_km" in data
    assert "duration_minutes" in data
    assert "base_fare" in data
    assert "final_fare" in data
    assert data["final_fare"] >= data["base_fare"]
    assert data["vehicle_category"]["id"] == 1


def test_fare_estimate_with_coupon(client: TestClient):
    payload = {
        "pickup_latitude": 30.9010,
        "pickup_longitude": 75.8573,
        "dropoff_latitude": 30.9920,
        "dropoff_longitude": 75.8930,
        "vehicle_category_id": 1,
        "coupon_code": "WELCOME50",
    }
    response = client.post("/api/bookings/estimate/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["discount"] == 50.0
    assert data["coupon_applied"] == "WELCOME50"


def test_create_booking_and_track(
    client: TestClient, customer_token: str, driver_user
):
    headers = {"Authorization": f"Bearer {customer_token}"}
    payload = {
        "pickup_address": "Ludhiana Railway Station",
        "pickup_latitude": 30.9010,
        "pickup_longitude": 75.8573,
        "dropoff_address": "Ludhiana Bus Stand",
        "dropoff_latitude": 30.9120,
        "dropoff_longitude": 75.8530,
        "vehicle_category_id": 1,
        "coupon_code": None,
    }
    create_res = client.post("/api/bookings/", json=payload, headers=headers)
    assert create_res.status_code == 201
    booking = create_res.json()
    assert "id" in booking
    assert booking["pickup_address"] == "Ludhiana Railway Station"
    assert booking["pickup_latitude"] == 30.9010
    assert booking["dropoff_latitude"] == 30.9120
    assert booking["final_fare"] > 0
    booking_id = booking["id"]

    # Now track booking
    track_res = client.get(f"/api/bookings/{booking_id}/track/", headers=headers)
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert "booking" in track_data
    assert track_data["booking"]["id"] == booking_id
    assert track_data["booking"]["pickup_latitude"] == 30.9010
    assert "driver" in track_data
    assert "eta_minutes" in track_data


def test_track_booking_unauthorized(client: TestClient, db_session):
    # Tracking unauthenticated
    res = client.get("/api/bookings/1/track/")
    assert res.status_code == 401
