import pytest
from fastapi.testclient import TestClient


def test_calculate_route_valid(client: TestClient):
    payload = {
        "pickup_latitude": 30.9010,
        "pickup_longitude": 75.8573,
        "dropoff_latitude": 30.9120,
        "dropoff_longitude": 75.8530,
    }
    response = client.post("/api/routes/calculate/", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "distance_km" in data
    assert "duration_minutes" in data
    assert "distance_meters" in data
    assert "duration_seconds" in data
    assert "polyline" in data
    assert "provider" in data
    assert data["distance_km"] > 0
    assert data["duration_minutes"] > 0
    assert isinstance(data["polyline"], list)
    assert len(data["polyline"]) > 0

    # Verify Leaflet [lat, lon] order
    first_pt = data["polyline"][0]
    assert len(first_pt) == 2
    # Latitude should be around 30.9
    assert 20.0 <= first_pt[0] <= 40.0
    # Longitude should be around 75.8
    assert 70.0 <= first_pt[1] <= 85.0


def test_calculate_route_identical_coordinates(client: TestClient):
    payload = {
        "pickup_latitude": 30.9010,
        "pickup_longitude": 75.8573,
        "dropoff_latitude": 30.9010,
        "dropoff_longitude": 75.8573,
    }
    response = client.post("/api/routes/calculate/", json=payload)
    assert response.status_code == 400


def test_calculate_route_invalid_coordinates(client: TestClient):
    payload = {
        "pickup_latitude": 130.9010,
        "pickup_longitude": 75.8573,
        "dropoff_latitude": 30.9120,
        "dropoff_longitude": 75.8530,
    }
    response = client.post("/api/routes/calculate/", json=payload)
    assert response.status_code in [400, 422]


def test_alternative_routes(client: TestClient):
    params = {
        "pickup_latitude": 30.9010,
        "pickup_longitude": 75.8573,
        "dropoff_latitude": 30.9120,
        "dropoff_longitude": 75.8530,
    }
    response = client.get("/api/routes/alternatives/", params=params)
    assert response.status_code == 200
    routes = response.json()
    assert isinstance(routes, list)
    assert len(routes) >= 1
    r = routes[0]
    assert "route_id" in r
    assert "distance_km" in r
    assert "duration_minutes" in r
    assert "polyline" in r
    assert "summary" in r
