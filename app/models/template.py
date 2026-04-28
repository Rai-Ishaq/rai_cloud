from sqlalchemy import String, Boolean, DateTime, Text, Integer, ForeignKey, Enum as SAEnum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, Any
import enum

from app.database import Base


class TemplateCategory(str, enum.Enum):
    marketing = "marketing"
    utility = "utility"
    authentication = "authentication"


class TemplateStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class TemplateHeaderType(str, enum.Enum):
    none = "none"
    text = "text"
    image = "image"
    video = "video"
    document = "document"


class Template(Base):
    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[TemplateCategory] = mapped_column(SAEnum(TemplateCategory), default=TemplateCategory.marketing)
    language: Mapped[str] = mapped_column(String(10), default="en")
    header_type: Mapped[TemplateHeaderType] = mapped_column(SAEnum(TemplateHeaderType), default=TemplateHeaderType.none)
    header_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    body_message: Mapped[str] = mapped_column(Text, nullable=False)
    footer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    buttons: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    # Meta template registration
    wa_template_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[TemplateStatus] = mapped_column(SAEnum(TemplateStatus), default=TemplateStatus.pending)
    use_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User", back_populates="templates")
