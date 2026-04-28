from sqlalchemy import String, Boolean, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional
import enum

from app.database import Base


class TeamRole(str, enum.Enum):
    admin = "admin"
    member = "member"
    viewer = "viewer"


class TeamMemberStatus(str, enum.Enum):
    pending = "pending"
    active = "active"
    removed = "removed"


class TeamMember(Base):
    __tablename__ = "team_members"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    member_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    invite_email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[TeamRole] = mapped_column(SAEnum(TeamRole), default=TeamRole.member)
    status: Mapped[TeamMemberStatus] = mapped_column(SAEnum(TeamMemberStatus), default=TeamMemberStatus.pending)

    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    joined_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User"] = relationship("User", foreign_keys=[owner_id], back_populates="team_owned")
    member_user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[member_user_id], back_populates="team_membership")
