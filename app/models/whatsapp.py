from sqlalchemy import String, Boolean, DateTime, Text, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional

from app.database import Base


class WhatsAppAccount(Base):
    __tablename__ = "whatsapp_accounts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    # Meta / WhatsApp Business identifiers
    waba_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)          # WhatsApp Business Account ID
    phone_number_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Phone Number ID
    phone_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)      # e.g. +923001234567
    display_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Facebook OAuth
    fb_user_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    fb_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)         # encrypted
    fb_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # System access token (long-lived, from WABA)
    system_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)    # encrypted

    # Webhook
    webhook_registered: Mapped[bool] = mapped_column(Boolean, default=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    connected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User", back_populates="whatsapp_account")
    conversations: Mapped[list["Conversation"]] = relationship("Conversation", back_populates="whatsapp_account")
