from fastapi import APIRouter, Depends, Query, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, delete as sql_delete
from datetime import datetime, timezone

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.campaign import Campaign, CampaignContact, CampaignStatus, CampaignContactStatus
from app.models.contact import Contact
from app.models.whatsapp import WhatsAppAccount
from app.schemas.campaign import CampaignCreate, CampaignUpdate, CampaignResponse, CampaignListResponse
from app.services.meta_api_service import MetaAPIService
from app.core.security import decrypt_token
from loguru import logger

router = APIRouter(prefix="/campaigns", tags=["Campaigns"])


def _campaign_to_response(c: Campaign) -> CampaignResponse:
    return CampaignResponse(
        id=c.id,
        name=c.name,
        message=c.message,
        status=c.status,
        scheduled_at=c.scheduled_at,
        started_at=c.started_at,
        completed_at=c.completed_at,
        total_count=c.total_count,
        sent_count=c.sent_count,
        delivered_count=c.delivered_count,
        read_count=c.read_count,
        failed_count=c.failed_count,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.get("", response_model=CampaignListResponse)
async def list_campaigns(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    q: str = Query(""),
    status: str = Query(""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Campaign).where(Campaign.user_id == current_user.id)
    if q:
        query = query.where(Campaign.name.ilike(f"%{q}%"))
    if status:
        query = query.where(Campaign.status == status)

    count = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    result = await db.execute(
        query.order_by(desc(Campaign.created_at)).offset((page - 1) * per_page).limit(per_page)
    )
    campaigns = result.scalars().all()
    return CampaignListResponse(
        campaigns=[_campaign_to_response(c) for c in campaigns],
        total=count,
        page=page,
        per_page=per_page,
    )


@router.post("", response_model=CampaignResponse, status_code=201)
async def create_campaign(
    body: CampaignCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    campaign = Campaign(
        user_id=current_user.id,
        name=body.name,
        message=body.message,
        template_id=body.template_id,
        scheduled_at=body.scheduled_at,
        total_count=len(body.contact_ids),
    )
    db.add(campaign)
    await db.flush()

    for contact_id in body.contact_ids:
        cc = CampaignContact(campaign_id=campaign.id, contact_id=contact_id)
        db.add(cc)
    await db.flush()
    await db.refresh(campaign)
    return _campaign_to_response(campaign)


@router.put("/{campaign_id}", response_model=CampaignResponse)
async def update_campaign(
    campaign_id: int,
    body: CampaignUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == current_user.id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    for field, value in body.model_dump(exclude_none=True, exclude={"contact_ids"}).items():
        setattr(campaign, field, value)

    if body.contact_ids is not None:
        # Delete existing campaign contacts without lazy-loading the relationship
        await db.execute(
            sql_delete(CampaignContact).where(CampaignContact.campaign_id == campaign_id)
        )
        for cid in body.contact_ids:
            cc = CampaignContact(campaign_id=campaign.id, contact_id=cid)
            db.add(cc)
        campaign.total_count = len(body.contact_ids)

    await db.flush()
    await db.refresh(campaign)
    return _campaign_to_response(campaign)


@router.delete("/{campaign_id}")
async def delete_campaign(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == current_user.id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    await db.delete(campaign)
    return {"message": "Campaign deleted.", "success": True}


@router.post("/{campaign_id}/launch")
async def launch_campaign(
    campaign_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == current_user.id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status == CampaignStatus.completed:
        raise HTTPException(status_code=400, detail="Campaign is already completed")
    if campaign.status == CampaignStatus.cancelled:
        raise HTTPException(status_code=400, detail="Campaign is cancelled")

    campaign.status = CampaignStatus.active
    campaign.started_at = datetime.now(timezone.utc)
    await db.flush()

    # Send via WhatsApp if account is connected; otherwise just mark active
    wa_result = await db.execute(
        select(WhatsAppAccount).where(
            WhatsAppAccount.user_id == current_user.id, WhatsAppAccount.is_active == True
        )
    )
    wa = wa_result.scalar_one_or_none()
    if wa:
        background_tasks.add_task(_send_campaign, campaign_id, wa.id, db)

    return {"message": "Campaign launched.", "success": True}


@router.post("/{campaign_id}/pause")
async def pause_campaign(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == current_user.id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign.status = CampaignStatus.paused
    return {"message": "Campaign paused.", "success": True}


@router.post("/{campaign_id}/cancel")
async def cancel_campaign(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == current_user.id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign.status = CampaignStatus.cancelled
    return {"message": "Campaign cancelled.", "success": True}


async def _send_campaign(campaign_id: int, wa_id: int, db: AsyncSession):
    """Background task: send messages to all pending campaign contacts."""
    try:
        result = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
        campaign = result.scalar_one_or_none()
        if not campaign:
            return

        wa_result = await db.execute(select(WhatsAppAccount).where(WhatsAppAccount.id == wa_id))
        wa = wa_result.scalar_one_or_none()
        if not wa:
            return

        token = decrypt_token(wa.fb_access_token)

        cc_result = await db.execute(
            select(CampaignContact).where(
                CampaignContact.campaign_id == campaign_id,
                CampaignContact.status == CampaignContactStatus.pending,
            ).join(Contact)
        )
        campaign_contacts = cc_result.scalars().all()

        for cc in campaign_contacts:
            if campaign.status != CampaignStatus.active:
                break
            try:
                contact_result = await db.execute(
                    select(Contact).where(Contact.id == cc.contact_id)
                )
                contact = contact_result.scalar_one_or_none()
                if not contact:
                    continue

                from app.utils.helpers import normalize_phone
                wa_id_str = normalize_phone(contact.phone)

                resp = await MetaAPIService.send_text_message(
                    wa.phone_number_id, token, wa_id_str, campaign.message
                )
                wa_msg_id = resp.get("messages", [{}])[0].get("id")

                cc.status = CampaignContactStatus.sent
                cc.wa_message_id = wa_msg_id
                cc.sent_at = datetime.now(timezone.utc)
                campaign.sent_count += 1
                await db.flush()
            except Exception as e:
                logger.error(f"Campaign send error for contact {cc.contact_id}: {e}")
                cc.status = CampaignContactStatus.failed
                campaign.failed_count += 1

        campaign.status = CampaignStatus.completed
        campaign.completed_at = datetime.now(timezone.utc)
        await db.commit()
    except Exception as e:
        logger.error(f"Campaign task error: {e}")
        await db.rollback()
