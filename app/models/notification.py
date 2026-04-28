from sqlalchemy import String, Boolean, DateTime, Text, Integer, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional
import enum

from app.database import Base


class NotificationType(str, enum.Enum):
    new_message = "new_message"
    team_invite = "team_invite"
    campaign_sent = "campaign_sent"
    payment_received = "payment_received"
    plan_expiring = "plan_expiring"
    plan_expired = "plan_expired"
    system = "system"
    whatsapp_connected = "whatsapp_connected"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notif_type: Mapped[NotificationType] = mapped_column(SAEnum(NotificationType), default=NotificationType.system)
    reference_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # conversation_id, campaign_id, etc.

    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="notifications")
