from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.contact import Contact
from app.models.inbox import Conversation, Message
from app.models.campaign import Campaign, CampaignStatus
from app.models.subscription import Subscription, SubscriptionStatus
from app.schemas.settings import DashboardStatsResponse
from datetime import datetime, timezone

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total_contacts = (await db.execute(
        select(func.count(Contact.id)).where(Contact.user_id == current_user.id)
    )).scalar_one()

    total_conversations = (await db.execute(
        select(func.count(Conversation.id)).where(Conversation.user_id == current_user.id)
    )).scalar_one()

    unread_messages = (await db.execute(
        select(func.sum(Conversation.unread_count)).where(Conversation.user_id == current_user.id)
    )).scalar_one() or 0

    total_messages = (await db.execute(
        select(func.count(Message.id)).join(Conversation).where(Conversation.user_id == current_user.id)
    )).scalar_one()

    active_campaigns = (await db.execute(
        select(func.count(Campaign.id)).where(
            Campaign.user_id == current_user.id,
            Campaign.status == CampaignStatus.active,
        )
    )).scalar_one()

    completed_campaigns = (await db.execute(
        select(func.count(Campaign.id)).where(
            Campaign.user_id == current_user.id,
            Campaign.status == CampaignStatus.completed,
        )
    )).scalar_one()

    # Subscription info
    sub_result = await db.execute(select(Subscription).where(Subscription.user_id == current_user.id))
    sub = sub_result.scalar_one_or_none()

    sub_status = None
    sub_plan = None
    days_remaining = None

    if sub:
        sub_status = sub.status.value
        sub_plan = sub.plan.value if sub.plan else None
        now = datetime.now(timezone.utc)
        if sub.status == SubscriptionStatus.trial and sub.trial_ends_at and sub.trial_ends_at > now:
            days_remaining = max(0, (sub.trial_ends_at - now).days)
        elif sub.status == SubscriptionStatus.active and sub.expires_at and sub.expires_at > now:
            days_remaining = max(0, (sub.expires_at - now).days)

    return DashboardStatsResponse(
        total_contacts=total_contacts,
        total_messages=total_messages,
        active_campaigns=active_campaigns,
        completed_campaigns=completed_campaigns,
        unread_messages=unread_messages,
        total_conversations=total_conversations,
        subscription_status=sub_status,
        subscription_plan=sub_plan,
        days_remaining=days_remaining,
    )
