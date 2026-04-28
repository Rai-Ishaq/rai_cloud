from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.team import TeamRole, TeamMemberStatus


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: TeamRole = TeamRole.member


class UpdateMemberRoleRequest(BaseModel):
    role: TeamRole


class TeamMemberResponse(BaseModel):
    id: int
    invite_email: str
    role: TeamRole
    status: TeamMemberStatus
    member_user_id: Optional[int]
    member_name: Optional[str] = None
    member_avatar: Optional[str] = None
    invited_at: datetime
    joined_at: Optional[datetime]

    model_config = {"from_attributes": True}


class TeamListResponse(BaseModel):
    members: List[TeamMemberResponse]
    total: int
