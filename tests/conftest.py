import os

os.environ["ROUTING_PROVIDER"] = "mock"
os.environ["GEOCODING_PROVIDER"] = "mock"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.dependencies import get_db
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.main import app
from app.models.coupon import Coupon
from app.models.user import User, UserRole
from app.models.vehicle_category import VehicleCategory


# SQLite in-memory test database
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    # Seed vehicle categories
    if not session.get(VehicleCategory, 1):
        cat1 = VehicleCategory(
            id=1,
            slug="cat-go",
            vehicle_type=5,
            category_name="Economy",
            base_fare=50.0,
            per_km_rate=12.0,
            per_minute_rate=1.5,
            minimum_fare=80.0,
            seating_capacity=4,
            is_active=True,
        )
        cat2 = VehicleCategory(
            id=2,
            slug="cat-prime",
            vehicle_type=5,
            category_name="Sedan",
            base_fare=80.0,
            per_km_rate=16.0,
            per_minute_rate=2.0,
            minimum_fare=120.0,
            seating_capacity=4,
            is_active=True,
        )
        session.add_all([cat1, cat2])

    # Seed coupons
    if not session.query(Coupon).filter_by(code="WELCOME50").first():
        coup = Coupon(
            code="WELCOME50",
            flat_discount=50.0,
            discount_percentage=0.0,
            max_discount=50.0,
            min_order_amount=100.0,
            is_active=True,
        )
        session.add(coup)

    session.commit()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def customer_user(db_session):
    user = User(
        first_name="Rohan",
        last_name="Sharma",
        email="rohan@example.com",
        phone="9876543210",
        hashed_password=hash_password("Password123!"),
        role=UserRole.CUSTOMER,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def customer_token(customer_user):
    return create_access_token(
        data={"sub": str(customer_user.id), "role": int(customer_user.role)}
    )


@pytest.fixture
def driver_user(db_session):
    driver = User(
        first_name="Sukhwinder",
        last_name="Singh",
        email="driver@example.com",
        phone="9876543211",
        hashed_password=hash_password("Password123!"),
        role=UserRole.RIDER,
        is_active=True,
        is_verified=True,
        is_online=True,
        current_latitude=30.9050,
        current_longitude=75.8550,
        vehicle_model="Maruti Swift Dzire",
        vehicle_plate="PB 10 XY 9999",
        rating=4.9,
    )
    db_session.add(driver)
    db_session.commit()
    db_session.refresh(driver)
    return driver


@pytest.fixture
def driver_token(driver_user):
    return create_access_token(
        data={"sub": str(driver_user.id), "role": int(driver_user.role)}
    )


@pytest.fixture
def admin_user(db_session):
    admin = User(
        first_name="Admin",
        last_name="System",
        email="admin@example.com",
        phone="9876543212",
        hashed_password=hash_password("Password123!"),
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture
def admin_token(admin_user):
    return create_access_token(
        data={"sub": str(admin_user.id), "role": int(admin_user.role)}
    )
