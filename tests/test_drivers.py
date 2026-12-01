import pytest
from fastapi.testclient import TestClient


def test_update_driver_location_as_driver(client: TestClient, driver_token: str):
    headers = {"Authorization": f"Bearer {driver_token}"}
    payload = {"latitude": 30.9010, "longitude": 75.8573}
    response = client.post("/api/drivers/location/", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["latitude"] == 30.9010
    assert data["longitude"] == 75.8573
    assert "last_updated" in data


def test_update_driver_location_as_customer(client: TestClient, customer_token: str):
    headers = {"Authorization": f"Bearer {customer_token}"}
    payload = {"latitude": 30.9010, "longitude": 75.8573}
    response = client.post("/api/drivers/location/", json=payload, headers=headers)
    assert response.status_code == 403


def test_find_nearby_drivers(client: TestClient, driver_user):
    params = {"latitude": 30.9010, "longitude": 75.8573, "radius_km": 5.0}
    response = client.get("/api/drivers/nearby/", params=params)
    assert response.status_code == 200
    data = response.json()
    assert "count" in data
    assert "drivers" in data
    assert data["count"] >= 1
    d = data["drivers"][0]
    assert "id" in d
    assert "latitude" in d
    assert "longitude" in d
    assert "distance_km" in d
    assert d["distance_km"] <= 5.0
