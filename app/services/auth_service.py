from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from fastapi import HTTPException, status
from datetime import datetime, timedelta, timezone
import secrets

from app.models.user import User, OTPCode, UserSession
from app.models.settings import UserSettings
from app.models.subscription import Subscription
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.utils.helpers import generate_rai_id, generate_otp, utc_now


class AuthService:

    @staticmethod
    async def register(db: AsyncSession, full_name: str, email: str, password: str,
                       phone: str | None = None, gender: str | None = None) -> User:
        # Check email exists
        result = await db.execute(select(User).where(User.email == email))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")

        # Generate unique RAI ID
        rai_id = generate_rai_id()
        while True:
            r = await db.execute(select(User).where(User.rai_id == rai_id))
            if not r.scalar_one_or_none():
                break
            rai_id = generate_rai_id()

        user = User(
            rai_id=rai_id,
            full_name=full_name,
            email=email,
            phone=phone,
            gender=gender,
            password_hash=hash_password(password),
        )
        db.add(user)
        await db.flush()

        # Create default settings for user
        settings_row = UserSettings(
            user_id=user.id,
            webhook_token=secrets.token_urlsafe(16),
        )
        db.add(settings_row)

        # Create empty subscription row
        subscription = Subscription(user_id=user.id)
        db.add(subscription)

        await db.flush()
        return user

    @staticmethod
    async def send_otp(db: AsyncSession, email: str, purpose: str) -> str:
        # Invalidate old OTPs
        await db.execute(
            update(OTPCode)
            .where(OTPCode.email == email, OTPCode.purpose == purpose, OTPCode.is_used == False)
            .values(is_used=True)
        )

        code = generate_otp()
        expires_at = utc_now() + timedelta(minutes=10)

        otp = OTPCode(email=email, code=code, purpose=purpose, expires_at=expires_at)
        db.add(otp)
        await db.flush()
        return code

    @staticmethod
    async def verify_otp(db: AsyncSession, email: str, code: str, purpose: str) -> bool:
        result = await db.execute(
            select(OTPCode).where(
                OTPCode.email == email,
                OTPCode.code == code,
                OTPCode.purpose == purpose,
                OTPCode.is_used == False,
                OTPCode.expires_at > utc_now(),
            )
        )
        otp = result.scalar_one_or_none()
        if not otp:
            raise HTTPException(status_code=400, detail="Invalid or expired OTP code")

        otp.is_used = True
        await db.flush()

        # Mark email verified on signup
        if purpose == "signup":
            await db.execute(
                update(User).where(User.email == email).values(is_email_verified=True)
            )
        return True

    @staticmethod
    async def login(db: AsyncSession, email: str, password: str, device_info: str | None = None) -> tuple[User, str, str]:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is deactivated")

        access_token = create_access_token({"sub": str(user.id)})
        refresh_token = create_refresh_token({"sub": str(user.id)})

        session = UserSession(
            user_id=user.id,
            refresh_token=refresh_token,
            device_info=device_info,
            expires_at=utc_now() + timedelta(days=30),
        )
        db.add(session)
        await db.flush()

        return user, access_token, refresh_token

    @staticmethod
    async def reset_password(db: AsyncSession, email: str, new_password: str) -> bool:
        await db.execute(
            update(User).where(User.email == email).values(password_hash=hash_password(new_password))
        )
        return True

    @staticmethod
    async def change_password(db: AsyncSession, user: User, old_password: str, new_password: str) -> bool:
        if not verify_password(old_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        await db.execute(
            update(User).where(User.id == user.id).values(password_hash=hash_password(new_password))
        )
        return True

    @staticmethod
    async def update_profile(db: AsyncSession, user: User, full_name: str | None,
                              phone: str | None, gender: str | None, avatar_url: str | None) -> User:
        updates = {}
        if full_name is not None:
            updates["full_name"] = full_name
        if phone is not None:
            updates["phone"] = phone
        if gender is not None:
            updates["gender"] = gender
        if avatar_url is not None:
            updates["avatar_url"] = avatar_url
        if updates:
            await db.execute(update(User).where(User.id == user.id).values(**updates))
            await db.refresh(user)
        return user

    @staticmethod
    async def logout(db: AsyncSession, user: User, refresh_token: str) -> bool:
        await db.execute(
            update(UserSession)
            .where(UserSession.user_id == user.id, UserSession.refresh_token == refresh_token)
            .values(is_active=False)
        )
        return True

    @staticmethod
    async def delete_account(db: AsyncSession, user: User) -> bool:
        await db.execute(update(User).where(User.id == user.id).values(is_active=False))
        return True
