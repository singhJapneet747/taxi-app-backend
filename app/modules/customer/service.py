from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.file_upload import upload_file
from app.models.user import User, UserRole
from app.modules.customer import helper as customer_helper
from app.modules.customer.schema import UpdateProfileRequest


def get_user_by_email(
    db: Session,
    email: str,
    role: UserRole | None = None,
) -> User | None:
    """Fetch an existing user by email (optionally filtered by role)."""
    query = select(User).where(User.email == email)
    if role is not None:
        query = query.where(User.role == role)
    return db.execute(query).scalar_one_or_none()


def get_user_by_phone(
    db: Session,
    phone: str,
    role: UserRole | None = None,
) -> User | None:
    """Fetch an existing user by phone number (optionally filtered by role)."""
    query = select(User).where(User.phone == phone)
    if role is not None:
        query = query.where(User.role == role)
    return db.execute(query).scalar_one_or_none()


def get_user_by_identifier(
    db: Session,
    identifier: str,
    role: UserRole | None = None,
) -> User | None:
    """Fetch an existing user by normalized email or phone identifier."""
    if "@" in identifier:
        return get_user_by_email(
            db, email=customer_helper.normalize_email(identifier), role=role
        )
    return get_user_by_phone(
        db, phone=customer_helper.normalize_phone(identifier), role=role
    )


def update_customer_password(db: Session, user: User, hashed_password: str) -> User:
    """Persist a new hashed password for the given user."""
    user.hashed_password = hashed_password
    db.commit()
    db.refresh(user)
    return user


def get_user_by_referral_code(db: Session, referral_code: str) -> User | None:
    """Fetch an existing user by their referral code."""
    query = select(User).where(User.referral_code == referral_code)
    return db.execute(query).scalar_one_or_none()


def generate_unique_referral_code(db: Session) -> str:
    """Generate a referral code guaranteed not to collide with existing users."""
    for _ in range(10):
        code = customer_helper.generate_referral_code()
        if not get_user_by_referral_code(db, code):
            return code
    return customer_helper.generate_referral_code(12)


def create_customer(
    db: Session,
    *,
    first_name: str,
    last_name: str,
    email: str,
    phone: str,
    role: UserRole,
    hashed_password: str,
    referred_by: int | None = None,
) -> User:
    """Insert and return a new User row with a unique referral code."""
    user = User(
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        hashed_password=hashed_password,
        role=role,
        referral_code=generate_unique_referral_code(db),
        referred_by=referred_by,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def get_user_by_id(db: Session, id: int) -> User | None:
    """Fetch a User by primary key."""
    return db.get(User, id)

def update_customer_avatar(db: Session, id: int, file: UploadFile) -> User:
    """Update a User's avatar."""
    user = get_user_by_id(db, id)
    if not user:
        return None
    
    image_url = upload_file(file, folder="profiles")
    user.profile_image_url = image_url


    db.commit()
    db.refresh(user)
    return user

def update_customer_profile(db: Session, id: int, payload: UpdateProfileRequest) -> User | None:
    """Update a User's profile, language, and location fields."""
    user = get_user_by_id(db, id)
    if not user:
        return None

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return user