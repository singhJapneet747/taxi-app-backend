from fastapi import APIRouter,UploadFile,File, Depends, status
from sqlalchemy.orm import Session
from pathlib import Path
import shutil
import uuid

from app.core.response import ApiResponse
from app.db.session import get_db
from app.modules.customer import controller as customer_controller
from app.modules.customer.schema import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/customer", tags=["Customer"])

UPLOAD_DIR = Path("uploads/profiles")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)



@router.get("/ping", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
def ping():
    return customer_controller.ping_customer()


@router.post(
    "/register",
    response_model=ApiResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    return customer_controller.register(db, payload)


@router.post("/login", response_model=ApiResponse[LoginResponse], status_code=status.HTTP_200_OK)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return customer_controller.login(db, payload)



@router.post("/forgot-password", response_model=ApiResponse[str], status_code=status.HTTP_200_OK)
async def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    return customer_controller.forgot_password(db, payload)


@router.post("/verify-otp", response_model=ApiResponse[VerifyOtpResponse], status_code=status.HTTP_200_OK)
async def verify_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    return customer_controller.verify_otp(db, payload)


@router.post("/reset-password", response_model=ApiResponse[None], status_code=status.HTTP_200_OK)
async def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    return customer_controller.reset_password(db, payload)





@router.get("/profile", response_model=ApiResponse[UserResponse])
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return customer_controller.get_customer(db, current_user.id)


@router.post('/upload/avatar',response_model=ApiResponse[UserResponse])
async def upload_avatar(
    file:UploadFile=File(...),
    db:Session=Depends(get_db),
    current_user:User=Depends(get_current_user)
):
    return await customer_controller.upload_avatar(db,current_user.id,file)


@router.post("/update-profile", response_model=ApiResponse[UserResponse])
def update_profile(
    payload: UpdateProfileRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return customer_controller.update_profile(db, current_user.id,payload)

