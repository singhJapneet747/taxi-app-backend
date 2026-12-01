import secrets
import string

_REFERRAL_ALPHABET = string.ascii_uppercase + string.digits


def normalize_email(email: str) -> str:
    """Trim whitespace and lowercase email before DB lookup/storage."""
    return email.strip().lower()


def normalize_phone(phone: str) -> str:
    """Strip surrounding spaces from a phone number."""
    return phone.strip()


def generate_referral_code(length: int = 8) -> str:
    """Generate an uppercase alphanumeric referral code."""
    return "".join(secrets.choice(_REFERRAL_ALPHABET) for _ in range(length))
