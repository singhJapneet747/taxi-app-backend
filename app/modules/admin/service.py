from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.driver_document import DocumentType, DriverDocument, VerificationStatus
from app.models.user import User, UserRole
from app.models.vehicle import VehicleType
from app.models.vehicle_category import VehicleCategory
from app.modules.admin.schema import VehicleCategoryCreateRequest


def list_users_by_role(
    db: Session,
    *,
    role: UserRole,
    search: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    limit: int = 10,
) -> tuple[list[User], int]:
    """Fetch paginated users for a role with optional search and active filter."""
    filters = [User.role == int(role)]

    if is_active is not None:
        filters.append(User.is_active == is_active)

    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
            )
        )

    total = db.scalar(select(func.count(User.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = (
        db.scalars(
            select(User)
            .where(*filters)
            .order_by(User.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return list(items), total


def get_user_by_id_and_role(
    db: Session,
    *,
    user_id: int,
    role: UserRole,
) -> User | None:
    """Fetch a single user by ID and role."""
    query = select(User).where(User.id == user_id, User.role == int(role))
    return db.execute(query).scalar_one_or_none()


def get_vehicle_category_by_type_and_name(
    db: Session,
    *,
    vehicle_type: VehicleType,
    category_name: str,
) -> VehicleCategory | None:
    """Check if a vehicle category already exists for a given type and name."""
    query = select(VehicleCategory).where(
        VehicleCategory.vehicle_type == int(vehicle_type),
        func.lower(VehicleCategory.category_name) == category_name.strip().lower(),
    )
    return db.execute(query).scalar_one_or_none()


def create_vehicle_category(
    db: Session,
    payload: VehicleCategoryCreateRequest,
) -> VehicleCategory:
    """Insert and return a new vehicle category."""
    category = VehicleCategory(
        vehicle_type=int(payload.vehicle_type),
        category_name=payload.category_name.strip(),
        description=payload.description.strip() if payload.description else None,
        seating_capacity=payload.seating_capacity,
        is_active=payload.is_active,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def list_driver_documents(
    db: Session,
    *,
    driver_id: int | None = None,
    document_type: DocumentType | None = None,
    verification_status: VerificationStatus | None = None,
    page: int = 1,
    limit: int = 10,
) -> tuple[list[DriverDocument], int]:
    """Fetch paginated driver documents with optional driver, type, and status filters."""
    filters = []
    if driver_id is not None:
        filters.append(DriverDocument.driver_id == driver_id)
    if document_type is not None:
        filters.append(DriverDocument.document_type == int(document_type))
    if verification_status is not None:
        filters.append(DriverDocument.verification_status == int(verification_status))

    total = db.scalar(select(func.count(DriverDocument.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = (
        db.scalars(
            select(DriverDocument)
            .where(*filters)
            .order_by(DriverDocument.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return list(items), total


def get_driver_document_by_id(db: Session, document_id: int) -> DriverDocument | None:
    """Fetch any driver document by ID."""
    return db.get(DriverDocument, document_id)


def update_document_verification(
    db: Session,
    *,
    document: DriverDocument,
    verification_status: VerificationStatus,
    rejection_reason: str | None = None,
) -> DriverDocument:
    """Approve or reject a driver document and sync driver verification status."""
    document.verification_status = int(verification_status)
    document.rejection_reason = (
        rejection_reason.strip()
        if verification_status == VerificationStatus.REJECTED and rejection_reason
        else None
    )
    db.flush()

    driver = db.get(User, document.driver_id)
    if driver:
        if verification_status == VerificationStatus.REJECTED:
            driver.is_verified = False
        elif verification_status == VerificationStatus.APPROVED:
            approved_types = set(
                db.scalars(
                    select(DriverDocument.document_type).where(
                        DriverDocument.driver_id == document.driver_id,
                        DriverDocument.verification_status == int(VerificationStatus.APPROVED),
                    )
                ).all()
            )
            required_types = {int(doc_type) for doc_type in DocumentType}
            if required_types.issubset(approved_types):
                driver.is_verified = True

    db.commit()
    db.refresh(document)
    return document
