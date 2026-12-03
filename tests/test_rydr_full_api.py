import io
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.security import create_email_verification_token
from app.models.otp import OtpPurpose
from app.models.user import User, UserRole
from app.modules.customer import otp_service


def test_swagger_and_openapi_schema(client: TestClient):
    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert "swagger-ui" in docs_res.text.lower()

    openapi_res = client.get("/openapi.json")
    assert openapi_res.status_code == 200
    schema = openapi_res.json()
    paths = schema["paths"]

    expected_paths = [
        "/api/auth/register/",
        "/api/auth/login/",
        "/api/auth/logout/",
        "/api/auth/token/refresh/",
        "/api/auth/forgot-password/",
        "/api/auth/reset-password/",
        "/api/auth/me/",
        "/api/auth/verify-email/",
        "/api/auth/verify-phone/",
        "/api/users/profile/",
        "/api/users/profile/image/",
        "/api/users/addresses/",
        "/api/locations/autocomplete/",
        "/api/locations/geocode/",
        "/api/locations/reverse-geocode/",
        "/api/routes/calculate/",
        "/api/routes/alternatives/",
        "/api/vehicles/categories/",
        "/api/vehicles/",
        "/api/bookings/estimate/",
        "/api/bookings/",
        "/api/bookings/{booking_id}/",
        "/api/bookings/{booking_id}/cancel/",
        "/api/bookings/{booking_id}/accept/",
        "/api/bookings/{booking_id}/reject/",
        "/api/bookings/{booking_id}/status/",
        "/api/bookings/{booking_id}/track/",
        "/api/drivers/register/",
        "/api/drivers/login/",
        "/api/v1/admin/login",
        "/api/drivers/documents/",
        "/api/drivers/profile/",
        "/api/drivers/availability/",
        "/api/drivers/earnings/",
        "/api/drivers/bookings/",
        "/api/drivers/location/",
        "/api/drivers/nearby/",
        "/api/admin/drivers/",
        "/api/admin/drivers/{driver_id}/verify/",
        "/api/payments/create-order/",
        "/api/payments/verify/",
        "/api/payments/history/",
        "/api/payments/refund/",
        "/api/notifications/",
        "/api/notifications/{notification_id}/read/",
        "/api/reviews/",
        "/api/coupons/",
        "/api/coupons/{coupon_id}/",
        "/api/support/tickets/",
        "/api/admin/dashboard/",
        "/api/admin/customers/",
        "/api/admin/bookings/",
        "/api/admin/settings/",
    ]
    for p in expected_paths:
        assert p in paths, f"Missing OpenAPI path: {p}"

    assert "HTTPBearer" in schema["components"]["securitySchemes"]


def test_auth_full_lifecycle(client: TestClient, db_session):
    # 1. Register
    reg_res = client.post(
        "/api/auth/register/",
        json={
            "full_name": "John Doe",
            "email": "john.doe@example.com",
            "phone": "+1234567890",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_data = reg_res.json()
    assert reg_data["user"]["email"] == "john.doe@example.com"
    assert reg_data["user"]["role"] == "customer"
    assert "access" in reg_data
    assert "refresh" in reg_data

    # 2. Login
    login_res = client.post(
        "/api/auth/login/",
        json={
            "email": "john.doe@example.com",
            "password": "Password@123",
            "role": "customer",
        },
    )
    assert login_res.status_code == 200
    tokens = login_res.json()
    access = tokens["access"]
    refresh = tokens["refresh"]

    # 3. /me
    me_res = client.get(
        "/api/auth/me/",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "John Doe"

    # 4. Token refresh (and old refresh rotation)
    ref_res = client.post("/api/auth/token/refresh/", json={"refresh": refresh})
    assert ref_res.status_code == 200
    new_access = ref_res.json()["access"]
    new_refresh = ref_res.json()["refresh"]
    assert new_access != access

    # Reusing rotated refresh fails
    reuse_res = client.post("/api/auth/token/refresh/", json={"refresh": refresh})
    assert reuse_res.status_code == 401

    # 5. Forgot & reset password
    fp_res = client.post(
        "/api/auth/forgot-password/",
        json={"email": "john.doe@example.com"},
    )
    assert fp_res.status_code == 200
    user = db_session.query(User).filter_by(email="john.doe@example.com").first()
    otp = otp_service.generate_otp(
        db_session,
        identifier="john.doe@example.com",
        user_type="customer",
        purpose=OtpPurpose.FORGOT_PASSWORD,
        user_id=user.id,
    )
    rp_res = client.post(
        "/api/auth/reset-password/",
        json={
            "email": "john.doe@example.com",
            "token": otp,
            "password": "NewPassword@123",
            "confirm_password": "NewPassword@123",
        },
    )
    assert rp_res.status_code == 200

    # Login with new password succeeds
    login2 = client.post(
        "/api/auth/login/",
        json={
            "email": "john.doe@example.com",
            "password": "NewPassword@123",
            "role": "customer",
        },
    )
    assert login2.status_code == 200
    access2 = login2.json()["access"]
    refresh2 = login2.json()["refresh"]

    # 6. Verify email & phone
    email_tok = create_email_verification_token(user.id, user.email)
    ve_res = client.post("/api/auth/verify-email/", json={"token": email_tok})
    assert ve_res.status_code == 200

    phone_otp = otp_service.generate_otp(
        db_session,
        identifier="+1234567890",
        user_type="customer",
        purpose=OtpPurpose.PHONE_VERIFY,
        user_id=user.id,
    )
    vp_res = client.post(
        "/api/auth/verify-phone/",
        json={"phone": "+1234567890", "otp": phone_otp},
    )
    assert vp_res.status_code == 200

    # 7. Logout revokes token
    logout_res = client.post(
        "/api/auth/logout/",
        json={"refresh": refresh2},
        headers={"Authorization": f"Bearer {access2}"},
    )
    assert logout_res.status_code == 200

    me_after = client.get(
        "/api/auth/me/",
        headers={"Authorization": f"Bearer {access2}"},
    )
    assert me_after.status_code == 401


def test_user_profile_and_image_upload(client: TestClient, customer_token: str):
    headers = {"Authorization": f"Bearer {customer_token}"}

    get_res = client.get("/api/users/profile/", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["email"] == "rohan@example.com"

    upd_res = client.put(
        "/api/users/profile/",
        json={"full_name": "Rohan Kumar", "city": "New Delhi"},
        headers=headers,
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["city"] == "New Delhi"
    assert upd_res.json()["first_name"] == "Rohan"
    assert upd_res.json()["last_name"] == "Kumar"

    fake_png = io.BytesIO(b"\x89PNG\r\n\x1a\nfake-image-bytes")
    img_res = client.post(
        "/api/users/profile/image/",
        files={"image": ("avatar.png", fake_png, "image/png")},
        headers=headers,
    )
    assert img_res.status_code == 200
    assert img_res.json()["avatar_url"].startswith("/uploads/profiles/")


def test_vehicles_categories_and_crud(
    client: TestClient, driver_token: str, customer_token: str
):
    # Categories public
    cat_res = client.get("/api/vehicles/categories/")
    assert cat_res.status_code == 200
    cats = cat_res.json()
    assert len(cats) >= 2
    cat_id = cats[0]["id"]

    # Customer cannot manage vehicles
    cust_v = client.get(
        "/api/vehicles/",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert cust_v.status_code == 403

    drv_headers = {"Authorization": f"Bearer {driver_token}"}
    create_res = client.post(
        "/api/vehicles/",
        json={
            "category_id": cat_id,
            "brand": "Maruti",
            "model": "Swift",
            "color": "White",
            "registration_number": "DL01AB1234",
        },
        headers=drv_headers,
    )
    assert create_res.status_code == 201, create_res.text
    vehicle_id = create_res.json()["id"]

    list_res = client.get("/api/vehicles/", headers=drv_headers)
    assert list_res.status_code == 200
    assert any(v["id"] == vehicle_id for v in list_res.json())

    upd_res = client.put(
        f"/api/vehicles/{vehicle_id}/",
        json={"color": "Silver"},
        headers=drv_headers,
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["color"] == "Silver"

    del_res = client.delete(f"/api/vehicles/{vehicle_id}/", headers=drv_headers)
    assert del_res.status_code == 200


def test_driver_onboarding_admin_verification_and_ride_lifecycle(
    client: TestClient, db_session, customer_user, customer_token: str, admin_token: str
):
    # Give customer wallet balance for payment test
    customer_user.wallet_balance = Decimal("1000.00")
    db_session.commit()

    # 1. Register new driver
    drv_reg = client.post(
        "/api/drivers/register/",
        json={
            "full_name": "Vikram Driver",
            "email": "vikram.driver@example.com",
            "phone": "+919876543299",
            "password": "Password@123",
            "license_number": "DL123456",
        },
    )
    assert drv_reg.status_code == 201, drv_reg.text
    drv_data = drv_reg.json()
    drv_id = drv_data["user"]["id"]
    drv_headers = {"Authorization": f"Bearer {drv_data['access']}"}

    # Unverified driver cannot go online
    avail_fail = client.put(
        "/api/drivers/availability/",
        json={"is_online": True},
        headers=drv_headers,
    )
    assert avail_fail.status_code == 403

    # 2. Upload driver document
    doc_res = client.post(
        "/api/drivers/documents/",
        data={"document_type": "driving_licence", "licence_number": "DL123456"},
        files={"file": ("dl.pdf", io.BytesIO(b"%PDF-1.4 mock"), "application/pdf")},
        headers=drv_headers,
    )
    assert doc_res.status_code == 201, doc_res.text

    # 3. Admin lists drivers and verifies driver
    adm_headers = {"Authorization": f"Bearer {admin_token}"}
    adm_list = client.get("/api/admin/drivers/?status=pending", headers=adm_headers)
    assert adm_list.status_code == 200
    assert any(d["id"] == drv_id for d in adm_list.json()["results"])

    verify_res = client.patch(
        f"/api/admin/drivers/{drv_id}/verify/",
        json={"status": "approved", "reason": None},
        headers=adm_headers,
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["is_verified"] is True
    assert verify_res.json()["verification_status"] == "approved"

    # 4. Now verified driver goes online & updates location
    avail_ok = client.put(
        "/api/drivers/availability/",
        json={"is_online": True},
        headers=drv_headers,
    )
    assert avail_ok.status_code == 200
    assert avail_ok.json()["is_online"] is True

    loc_ok = client.post(
        "/api/drivers/location/",
        json={"latitude": 28.6315, "longitude": 77.2167},
        headers=drv_headers,
    )
    assert loc_ok.status_code == 200

    # 5. Customer estimates fare using string category slug & creates booking
    cust_headers = {"Authorization": f"Bearer {customer_token}"}
    est_res = client.post(
        "/api/bookings/estimate/",
        json={
            "pickup_latitude": 28.6315,
            "pickup_longitude": 77.2167,
            "dropoff_latitude": 28.495,
            "dropoff_longitude": 77.0895,
            "vehicle_category_id": "cat-go",
            "coupon_code": "WELCOME50",
        },
    )
    assert est_res.status_code == 200
    assert est_res.json()["discount"] == 50.0

    bk_res = client.post(
        "/api/bookings/",
        json={
            "pickup_address": "Connaught Place, New Delhi",
            "pickup_latitude": 28.6315,
            "pickup_longitude": 77.2167,
            "dropoff_address": "Cyber Hub, Gurugram",
            "dropoff_latitude": 28.495,
            "dropoff_longitude": 77.0895,
            "vehicle_category_id": "cat-go",
            "coupon_code": "WELCOME50",
        },
        headers=cust_headers,
    )
    assert bk_res.status_code == 201, bk_res.text
    booking = bk_res.json()
    bk_id = booking["id"]
    ride_otp = booking["otp"]
    assert booking["driver_id"] == drv_id
    assert ride_otp and len(ride_otp) == 4

    # Driver cannot see OTP in driver bookings list
    drv_bks = client.get("/api/drivers/bookings/", headers=drv_headers)
    assert drv_bks.status_code == 200
    matched = [b for b in drv_bks.json()["results"] if b["id"] == bk_id][0]
    assert matched["otp"] is None

    # 6. Driver rejects, booking moves to searching, then driver accepts
    rej_res = client.post(
        f"/api/bookings/{bk_id}/reject/",
        json={"reason": "Too far"},
        headers=drv_headers,
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "searching"

    acc_res = client.post(f"/api/bookings/{bk_id}/accept/", headers=drv_headers)
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == "accepted"

    # Fetch updated OTP as customer
    bk_cust = client.get(f"/api/bookings/{bk_id}/", headers=cust_headers).json()
    ride_otp = bk_cust["otp"]
    assert ride_otp is not None

    # 7. Ride lifecycle: arrived -> in_progress (OTP check) -> completed
    arr_res = client.patch(
        f"/api/bookings/{bk_id}/status/",
        json={"status": "arrived"},
        headers=drv_headers,
    )
    assert arr_res.status_code == 200

    # Invalid OTP fails
    bad_start = client.patch(
        f"/api/bookings/{bk_id}/status/",
        json={"status": "in_progress", "otp": "0000"},
        headers=drv_headers,
    )
    assert bad_start.status_code == 400

    # Invalid jump directly to completed fails
    bad_complete = client.patch(
        f"/api/bookings/{bk_id}/status/",
        json={"status": "completed"},
        headers=drv_headers,
    )
    assert bad_complete.status_code == 400

    # Valid OTP starts ride
    start_res = client.patch(
        f"/api/bookings/{bk_id}/status/",
        json={"status": "in_progress", "otp": ride_otp},
        headers=drv_headers,
    )
    assert start_res.status_code == 200
    assert start_res.json()["status"] == "in_progress"

    comp_res = client.patch(
        f"/api/bookings/{bk_id}/status/",
        json={"status": "completed"},
        headers=drv_headers,
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "completed"

    # 8. Driver earnings reflects completed booking
    earn_res = client.get("/api/drivers/earnings/", headers=drv_headers)
    assert earn_res.status_code == 200
    assert earn_res.json()["completed_rides"] == 1
    assert earn_res.json()["total_earnings"] == booking["final_fare"]

    # 9. Payments: unconfigured gateway returns 503; wallet payment & refund work
    unconf = client.post(
        "/api/payments/create-order/",
        json={"booking_id": bk_id, "method": "razorpay"},
        headers=cust_headers,
    )
    assert unconf.status_code == 503

    wlt_ord = client.post(
        "/api/payments/create-order/",
        json={"booking_id": bk_id, "method": "wallet"},
        headers=cust_headers,
    )
    assert wlt_ord.status_code == 201
    order_id = wlt_ord.json()["order_id"]

    wlt_ver = client.post(
        "/api/payments/verify/",
        json={"booking_id": bk_id, "order_id": order_id},
        headers=cust_headers,
    )
    assert wlt_ver.status_code == 200
    assert wlt_ver.json()["status"] == "paid"
    payment_db_id = wlt_ver.json()["id"]

    hist = client.get("/api/payments/history/", headers=cust_headers)
    assert hist.status_code == 200
    assert hist.json()["count"] == 1

    ref = client.post(
        "/api/payments/refund/",
        json={"payment_id": str(payment_db_id), "reason": "Test refund"},
        headers=cust_headers,
    )
    assert ref.status_code == 200
    assert ref.json()["status"] == "refunded"

    # 10. Reviews (create + duplicate prevention + driver rating update)
    rev_res = client.post(
        "/api/reviews/",
        json={"booking_id": bk_id, "rating": 5, "comment": "Great ride!"},
        headers=cust_headers,
    )
    assert rev_res.status_code == 201
    dup_rev = client.post(
        "/api/reviews/",
        json={"booking_id": bk_id, "rating": 4},
        headers=cust_headers,
    )
    assert dup_rev.status_code == 400
    list_rev = client.get(f"/api/reviews/?driver_id={drv_id}", headers=cust_headers)
    assert list_rev.status_code == 200
    assert list_rev.json()["count"] == 1

    # 11. Notifications list and mark read
    notif_res = client.get("/api/notifications/", headers=cust_headers)
    assert notif_res.status_code == 200
    assert notif_res.json()["count"] >= 1
    nid = notif_res.json()["results"][0]["id"]
    read_res = client.patch(f"/api/notifications/{nid}/read/", headers=cust_headers)
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True

    # 12. Coupons CRUD (admin vs customer permission)
    cust_coup = client.post(
        "/api/coupons/",
        json={"code": "HACK50", "flat_discount": 50},
        headers=cust_headers,
    )
    assert cust_coup.status_code == 403

    adm_coup = client.post(
        "/api/coupons/",
        json={"code": "RYDR100", "flat_discount": 100, "min_order_amount": 150, "usage_limit": 5},
        headers=adm_headers,
    )
    assert adm_coup.status_code == 201
    coup_id = adm_coup.json()["id"]

    list_coup = client.get("/api/coupons/", headers=cust_headers)
    assert list_coup.status_code == 200
    assert any(c["code"] == "RYDR100" for c in list_coup.json()["results"])

    del_coup = client.delete(f"/api/coupons/{coup_id}/", headers=adm_headers)
    assert del_coup.status_code == 200

    # 13. Support tickets
    tk_res = client.post(
        "/api/support/tickets/",
        json={
            "subject": "Ride issue",
            "description": "Need receipt copy for recent ride.",
            "priority": "medium",
            "booking_id": bk_id,
        },
        headers=cust_headers,
    )
    assert tk_res.status_code == 201
    tk_list = client.get("/api/support/tickets/", headers=cust_headers)
    assert tk_list.status_code == 200
    assert tk_list.json()["count"] == 1

    # 14. Admin dashboard, customers, bookings, settings
    dash = client.get("/api/admin/dashboard/", headers=adm_headers)
    assert dash.status_code == 200
    assert dash.json()["completed_bookings"] >= 1

    custs = client.get("/api/admin/customers/", headers=adm_headers)
    assert custs.status_code == 200
    assert custs.json()["count"] >= 1

    bks_adm = client.get("/api/admin/bookings/", headers=adm_headers)
    assert bks_adm.status_code == 200
    assert bks_adm.json()["count"] >= 1

    settings_get = client.get("/api/admin/settings/", headers=adm_headers)
    assert settings_get.status_code == 200
    settings_put = client.put(
        "/api/admin/settings/",
        json={"surge_multiplier": 1.25, "base_commission_percentage": 18.0},
        headers=adm_headers,
    )
    assert settings_put.status_code == 200
    assert settings_put.json()["surge_multiplier"] == 1.25

    # Non-admin denied admin endpoints
    assert client.get("/api/admin/dashboard/", headers=cust_headers).status_code == 403


def test_booking_cancellation_flow(client: TestClient, customer_token: str):
    cust_headers = {"Authorization": f"Bearer {customer_token}"}
    bk_res = client.post(
        "/api/bookings/",
        json={
            "pickup_address": "Connaught Place",
            "pickup_latitude": 28.6315,
            "pickup_longitude": 77.2167,
            "dropoff_address": "India Gate",
            "dropoff_latitude": 28.6129,
            "dropoff_longitude": 77.2295,
            "vehicle_category_id": 1,
        },
        headers=cust_headers,
    )
    assert bk_res.status_code == 201
    bk_id = bk_res.json()["id"]

    cancel_res = client.post(
        f"/api/bookings/{bk_id}/cancel/",
        json={"reason": "Plans changed"},
        headers=cust_headers,
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert cancel_res.json()["cancellation_reason"] == "Plans changed"

    # Cannot cancel twice
    cancel_again = client.post(
        f"/api/bookings/{bk_id}/cancel/",
        json={"reason": "Again"},
        headers=cust_headers,
    )
    assert cancel_again.status_code == 400
