from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.driver_document import DocumentType, DriverDocument, VerificationStatus
from app.models.vehicle import Vehicle, VehicleType
from app.models.vehicle_category import VehicleCategory
from app.modules.rider.schema import VehicleCreateRequest


def list_vehicle_categories(
    db: Session,
    *,
    vehicle_type: VehicleType | None = None,
    active_only: bool = True,
) -> list[VehicleCategory]:
    """Fetch vehicle categories optionally filtered by vehicle_type and active flag."""
    query = select(VehicleCategory)
    if active_only:
        query = query.where(VehicleCategory.is_active.is_(True))
    if vehicle_type is not None:
        query = query.where(VehicleCategory.vehicle_type == int(vehicle_type))
    query = query.order_by(VehicleCategory.vehicle_type.asc(), VehicleCategory.id.asc())
    return list(db.scalars(query).all())


def get_vehicle_category_by_id(db: Session, category_id: int) -> VehicleCategory | None:
    """Fetch a vehicle category by ID."""
    return db.get(VehicleCategory, category_id)


def get_vehicle_by_registration(db: Session, registration_number: str) -> Vehicle | None:
    """Fetch a vehicle by registration number."""
    query = select(Vehicle).where(Vehicle.registration_number == registration_number)
    return db.execute(query).scalar_one_or_none()


def create_vehicle(
    db: Session,
    *,
    driver_id: int,
    payload: VehicleCreateRequest,
    registration_number: str,
) -> Vehicle:
    """Insert and return a new vehicle owned by driver_id."""
    vehicle = Vehicle(
        driver_id=driver_id,
        vehicle_type=int(payload.vehicle_type),
        vehicle_name=payload.vehicle_name.strip(),
        category_id=payload.category_id,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        color=payload.color.strip(),
        registration_number=registration_number,
        seating_capacity=payload.seating_capacity,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def list_driver_vehicles(db: Session, driver_id: int) -> list[Vehicle]:
    """Fetch all vehicles belonging to a driver."""
    query = (
        select(Vehicle)
        .where(Vehicle.driver_id == driver_id)
        .order_by(Vehicle.id.desc())
    )
    return list(db.scalars(query).all())


def get_driver_vehicle_by_id(
    db: Session,
    *,
    vehicle_id: int,
    driver_id: int,
) -> Vehicle | None:
    """Fetch a single vehicle ensuring it belongs to driver_id."""
    query = select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.driver_id == driver_id)
    return db.execute(query).scalar_one_or_none()


def update_vehicle_image(db: Session, vehicle: Vehicle, image_url: str) -> Vehicle:
    """Persist the uploaded vehicle image path."""
    vehicle.vehicle_image = image_url
    db.commit()
    db.refresh(vehicle)
    return vehicle


def create_driver_document(
    db: Session,
    *,
    driver_id: int,
    document_type: DocumentType,
    document_number: str | None,
    licence_number: str | None,
    date_of_birth: date | None,
    licence_document: str,
    licence_expiry_date: date | None,
) -> DriverDocument:
    """Insert and return a new driver document with Pending status."""
    doc = DriverDocument(
        driver_id=driver_id,
        document_type=int(document_type),
        document_number=document_number.strip() if document_number else None,
        licence_number=licence_number.strip() if licence_number else None,
        date_of_birth=date_of_birth,
        licence_document=licence_document,
        licence_expiry_date=licence_expiry_date,
        verification_status=int(VerificationStatus.PENDING),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def list_driver_documents(
    db: Session,
    *,
    driver_id: int,
    document_type: DocumentType | None = None,
    verification_status: VerificationStatus | None = None,
) -> list[DriverDocument]:
    """Fetch documents belonging to a driver with optional type/status filters."""
    query = select(DriverDocument).where(DriverDocument.driver_id == driver_id)
    if document_type is not None:
        query = query.where(DriverDocument.document_type == int(document_type))
    if verification_status is not None:
        query = query.where(DriverDocument.verification_status == int(verification_status))
    query = query.order_by(DriverDocument.id.desc())
    return list(db.scalars(query).all())


def get_driver_document_by_id(
    db: Session,
    *,
    document_id: int,
    driver_id: int,
) -> DriverDocument | None:
    """Fetch a single document ensuring it belongs to driver_id."""
    query = select(DriverDocument).where(
        DriverDocument.id == document_id,
        DriverDocument.driver_id == driver_id,
    )
    return db.execute(query).scalar_one_or_none()

