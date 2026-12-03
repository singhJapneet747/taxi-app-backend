import pytest
from fastapi.testclient import TestClient


def test_customer_ping(client: TestClient):
    response = client.get("/api/v1/customer/ping")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["message"] == "Customer module is healthy"


def test_customer_register_and_login(client: TestClient):
    # 1. Register
    reg_payload = {
        "first_name": "Test",
        "last_name": "Customer",
        "email": "unique_customer@example.com",
        "phone": "9999988888",
        "password": "SecretPassword123!",
        "role": 1,
    }
    reg_res = client.post("/api/v1/customer/register", json=reg_payload)
    assert reg_res.status_code == 201
    assert reg_res.json()["success"] is True

    # 2. Login
    login_payload = {
        "email": "unique_customer@example.com",
        "password": "SecretPassword123!",
        "role": 1,
    }
    login_res = client.post("/api/v1/customer/login", json=login_payload)
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert login_data["success"] is True
    assert "access_token" in login_data["data"]

    token = login_data["data"]["access_token"]

    # 3. Fetch profile
    prof_res = client.get(
        "/api/v1/customer/profile",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["data"]["email"] == "unique_customer@example.com"


@pytest.mark.parametrize(
    ("identifier", "credential"),
    [
        ("email", {"password": "Password123!"}),
        ("email", {"otp": "0124"}),
        ("phone", {"password": "Password123!"}),
        ("phone", {"otp": "0124"}),
    ],
)
def test_customer_login_with_password_or_static_otp(
    client: TestClient, customer_user, identifier, credential
):
    payload = {identifier: getattr(customer_user, identifier), **credential}
    response = client.post("/api/v1/customer/login", json=payload)

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["access_token"]


@pytest.mark.parametrize(
    ("identifier", "credential"),
    [
        ("email", {"password": "Password123!"}),
        ("email", {"otp": "0124"}),
        ("phone", {"password": "Password123!"}),
        ("phone", {"otp": "0124"}),
    ],
)
def test_driver_login_with_password_or_static_otp(
    client: TestClient, driver_user, identifier, credential
):
    payload = {identifier: getattr(driver_user, identifier), **credential}
    response = client.post("/api/drivers/login/", json=payload)

    assert response.status_code == 200
    assert response.json()["user"]["role"] == "rider"
    assert response.json()["access"]


@pytest.mark.parametrize(
    ("identifier", "role", "fixture_name"),
    [
        ("email", "customer", "customer_user"),
        ("phone", "driver", "driver_user"),
    ],
)
def test_shared_auth_login_supports_static_otp(
    client: TestClient, request, identifier, role, fixture_name
):
    user = request.getfixturevalue(fixture_name)
    response = client.post(
        "/api/auth/login/",
        json={identifier: getattr(user, identifier), "otp": "0124", "role": role},
    )

    assert response.status_code == 200
    assert response.json()["user"]["role"] == ("rider" if role == "driver" else role)


def test_shared_auth_login_does_not_allow_admin_static_otp(client: TestClient, admin_user):
    response = client.post(
        "/api/auth/login/",
        json={"email": admin_user.email, "otp": "0124", "role": "admin"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize("identifier", ["email", "phone"])
def test_legacy_rider_login_accepts_static_otp(client: TestClient, driver_user, identifier):
    response = client.post(
        "/api/v1/rider/login",
        json={identifier: getattr(driver_user, identifier), "otp": "0124"},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["access_token"]


def test_admin_login_uses_dedicated_endpoint(client: TestClient, admin_user):
    response = client.post(
        "/api/v1/admin/login",
        json={"email": admin_user.email, "password": "Password123!"},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["access_token"]

    customer_login = client.post(
        "/api/v1/customer/login",
        json={
            "email": admin_user.email,
            "password": "Password123!",
            "role": 0,
        },
    )
    assert customer_login.status_code == 401
    assert customer_login.json()["success"] is False


def test_cors_preflight_and_headers(client: TestClient):
    # Test preflight OPTIONS request from React frontend on port 5173
    options_res = client.options(
        "/api/locations/autocomplete/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization,Content-Type",
        },
    )
    assert options_res.status_code == 200
    assert options_res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "GET" in options_res.headers.get("access-control-allow-methods", "")

    # Test actual GET request from frontend
    get_res = client.get(
        "/api/locations/autocomplete/?q=Railway",
        headers={"Origin": "http://localhost:3000"},
    )
    assert get_res.status_code == 200
    assert get_res.headers.get("access-control-allow-origin") == "http://localhost:3000"

