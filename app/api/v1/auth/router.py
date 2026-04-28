from fastapi import APIRouter, Depends, UploadFile, File, Request
from sqlalchemy.ext.asyncio import AsyncSession
import os, shutil, uuid

from app.database import get_db
from app.core.dependencies import get_current_user
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.schemas.auth import (
    RegisterRequest, LoginRequest, ForgotPasswordRequest,
    VerifyOTPRequest, ResetPasswordRequest, ChangePasswordRequest,
    UpdateProfileRequest, RefreshTokenRequest, TokenResponse,
    UserResponse, MessageResponse,
)
from app.models.user import User
from app.config import settings

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=MessageResponse, status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    user = await AuthService.register(
        db, body.full_name, body.email, body.password, body.phone, body.gender
    )
    code = await AuthService.send_otp(db, body.email, "signup")
    await EmailService.send_otp_email(body.email, code, "Email Verification")
    return {"message": "Registration successful. OTP sent to your email.", "success": True}


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    device_info = request.headers.get("User-Agent")
    user, access_token, refresh_token = await AuthService.login(db, body.email, body.password, device_info)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
    }


@router.post("/send-otp", response_model=MessageResponse)
async def send_otp(body: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    code = await AuthService.send_otp(db, body.email, "forgot_password")
    await EmailService.send_otp_email(body.email, code, "Password Reset")
    return {"message": "OTP sent to your email.", "success": True}


@router.post("/verify-otp", response_model=MessageResponse)
async def verify_otp(body: VerifyOTPRequest, db: AsyncSession = Depends(get_db)):
    await AuthService.verify_otp(db, body.email, body.code, body.purpose)
    return {"message": "OTP verified successfully.", "success": True}


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    await AuthService.verify_otp(db, body.email, body.code, "forgot_password")
    await AuthService.reset_password(db, body.email, body.new_password)
    return {"message": "Password reset successful.", "success": True}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/profile", response_model=UserResponse)
async def update_profile(
    body: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = await AuthService.update_profile(
        db, current_user, body.full_name, body.phone, body.gender, None
    )
    return user


@router.post("/profile/avatar", response_model=UserResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ext = os.path.splitext(file.filename or "avatar.jpg")[1]
    filename = f"{uuid.uuid4()}{ext}"
    path = os.path.join(settings.UPLOAD_DIR, "avatars", filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    avatar_url = f"/uploads/avatars/{filename}"
    user = await AuthService.update_profile(db, current_user, None, None, None, avatar_url)
    return user


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    body: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService.change_password(db, current_user, body.old_password, body.new_password)
    return {"message": "Password changed successfully.", "success": True}


@router.post("/logout", response_model=MessageResponse)
async def logout(
    body: RefreshTokenRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService.logout(db, current_user, body.refresh_token)
    return {"message": "Logged out successfully.", "success": True}


@router.delete("/account", response_model=MessageResponse)
async def delete_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService.delete_account(db, current_user)
    return {"message": "Account deleted successfully.", "success": True}
