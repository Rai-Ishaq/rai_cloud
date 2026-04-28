from sqlalchemy import String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional

from app.database import Base


class UserSettings(Base):
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    # Webhook
    webhook_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    webhook_token: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Facebook Page connection (separate from WhatsApp API)
    facebook_connected: Mapped[bool] = mapped_column(Boolean, default=False)
    facebook_page_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    facebook_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # encrypted

    # Preferences
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User", back_populates="settings")
