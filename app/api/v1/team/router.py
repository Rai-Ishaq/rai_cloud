from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.team import TeamMember, TeamMemberStatus
from app.schemas.team import InviteMemberRequest, UpdateMemberRoleRequest, TeamMemberResponse, TeamListResponse
from app.services.email_service import EmailService

router = APIRouter(prefix="/team", tags=["Team"])


@router.get("", response_model=TeamListResponse)
async def list_team(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TeamMember).where(
            TeamMember.owner_id == current_user.id,
            TeamMember.status != TeamMemberStatus.removed,
        )
    )
    members = result.scalars().all()
    members_out = []
    for m in members:
        data = TeamMemberResponse.model_validate(m)
        if m.member_user:
            data.member_name = m.member_user.full_name
            data.member_avatar = m.member_user.avatar_url
        members_out.append(data)
    return TeamListResponse(members=members_out, total=len(members_out))


@router.post("/invite", response_model=TeamMemberResponse, status_code=201)
async def invite_member(
    body: InviteMemberRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Check not already invited
    existing = await db.execute(
        select(TeamMember).where(
            TeamMember.owner_id == current_user.id,
            TeamMember.invite_email == body.email,
            TeamMember.status != TeamMemberStatus.removed,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Already invited")

    # Check if user exists
    user_result = await db.execute(select(User).where(User.email == body.email))
    existing_user = user_result.scalar_one_or_none()

    member = TeamMember(
        owner_id=current_user.id,
        invite_email=body.email,
        role=body.role,
        member_user_id=existing_user.id if existing_user else None,
    )
    db.add(member)
    await db.flush()

    await EmailService.send_team_invite(body.email, current_user.full_name, body.role.value)
    return member


@router.put("/{member_id}/role")
async def update_role(
    member_id: int,
    body: UpdateMemberRoleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TeamMember).where(TeamMember.id == member_id, TeamMember.owner_id == current_user.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    member.role = body.role
    return {"message": "Role updated.", "success": True}


@router.delete("/{member_id}")
async def remove_member(
    member_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TeamMember).where(TeamMember.id == member_id, TeamMember.owner_id == current_user.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    member.status = TeamMemberStatus.removed
    return {"message": "Member removed.", "success": True}
