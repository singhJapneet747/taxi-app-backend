import pytest
from fastapi.testclient import TestClient


def test_place_autocomplete(client: TestClient):
    response = client.get("/api/locations/autocomplete/?q=Railway Station")
    assert response.status_code == 200
    data = response.json()
    assert "results" in data
    assert len(data["results"]) > 0
    item = data["results"][0]
    assert "place_id" in item
    assert "name" in item
    assert "formatted_address" in item
    assert "latitude" in item
    assert "longitude" in item
    assert isinstance(item["latitude"], float)
    assert isinstance(item["longitude"], float)


def test_place_autocomplete_empty(client: TestClient):
    response = client.get("/api/locations/autocomplete/?q=")
    assert response.status_code in [400, 422]


def test_forward_geocoding(client: TestClient):
    response = client.get("/api/locations/geocode/?address=Ludhiana Railway Station")
    assert response.status_code == 200
    data = response.json()
    assert "address" in data
    assert "latitude" in data
    assert "longitude" in data
    assert abs(data["latitude"]) <= 90.0
    assert abs(data["longitude"]) <= 180.0


def test_reverse_geocoding(client: TestClient):
    response = client.get(
        "/api/locations/reverse-geocode/?latitude=30.9010&longitude=75.8573"
    )
    assert response.status_code == 200
    data = response.json()
    assert "formatted_address" in data
    assert "city" in data
    assert "state" in data
    assert "country" in data
    assert data["latitude"] == 30.9010
    assert data["longitude"] == 75.8573


def test_reverse_geocoding_invalid_coords(client: TestClient):
    response = client.get(
        "/api/locations/reverse-geocode/?latitude=150.0&longitude=75.8573"
    )
    assert response.status_code == 422
