import pytest
from fastapi.testclient import TestClient


def test_saved_addresses_unauthorized(client: TestClient):
    response = client.get("/api/users/addresses/")
    assert response.status_code == 401


def test_saved_addresses_crud(client: TestClient, customer_token: str):
    headers = {"Authorization": f"Bearer {customer_token}"}

    # 1. Initially empty
    get_res = client.get("/api/users/addresses/", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json() == []

    # 2. Create Home address
    payload = {
        "label": "Home",
        "address": "Ludhiana, Punjab, India",
        "latitude": 30.9010,
        "longitude": 75.8573,
    }
    create_res = client.post("/api/users/addresses/", json=payload, headers=headers)
    assert create_res.status_code == 201
    created_data = create_res.json()
    assert created_data["label"] == "Home"
    assert created_data["address"] == "Ludhiana, Punjab, India"
    assert created_data["latitude"] == 30.9010
    assert created_data["longitude"] == 75.8573
    addr_id = created_data["id"]

    # 3. List contains newly created address
    list_res = client.get("/api/users/addresses/", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) == 1
    assert items[0]["id"] == addr_id

    # 4. Delete address
    del_res = client.delete(f"/api/users/addresses/{addr_id}/", headers=headers)
    assert del_res.status_code == 200

    # 5. List is empty again
    list_res2 = client.get("/api/users/addresses/", headers=headers)
    assert list_res2.status_code == 200
    assert list_res2.json() == []


def test_saved_address_delete_other_user(
    client: TestClient, customer_token: str, driver_token: str
):
    # Customer creates address
    cust_headers = {"Authorization": f"Bearer {customer_token}"}
    payload = {
        "label": "Work",
        "address": "Ferozepur Road, Ludhiana",
        "latitude": 30.9050,
        "longitude": 75.8200,
    }
    res = client.post("/api/users/addresses/", json=payload, headers=cust_headers)
    assert res.status_code == 201
    addr_id = res.json()["id"]

    # Driver tries to delete customer's address
    driver_headers = {"Authorization": f"Bearer {driver_token}"}
    del_res = client.delete(f"/api/users/addresses/{addr_id}/", headers=driver_headers)
    assert del_res.status_code == 403
