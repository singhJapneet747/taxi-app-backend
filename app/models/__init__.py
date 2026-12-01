from app.models.driver_document import DocumentType, DriverDocument, VerificationStatus
from app.models.otp import Otp, OtpPurpose
from app.models.user import User, UserRole
from app.models.saved_address import SavedAddress
from app.models.coupon import Coupon
from app.models.booking import Booking
from app.models.driver_location import DriverLocationLog
from app.models.vehicle import Vehicle, VehicleType
from app.models.vehicle_category import VehicleCategory

__all__ = [
    "User",
    "UserRole",
    "SavedAddress",
    "Coupon",
    "Booking",
    "DriverLocationLog",
    "Otp",
    "OtpPurpose",
    "Vehicle",
    "VehicleType",
    "VehicleCategory",
    "DriverDocument",
    "DocumentType",
    "VerificationStatus",
]
