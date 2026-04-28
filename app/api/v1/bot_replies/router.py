from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, update

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.bot_reply import BotReply
from app.schemas.bot_reply import BotReplyCreate, BotReplyUpdate, BotReplyResponse, BotReplyListResponse

router = APIRouter(prefix="/bot-replies", tags=["Bot Replies"])


@router.get("", response_model=BotReplyListResponse)
async def list_bot_replies(
    q: str = Query(""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(BotReply).where(BotReply.user_id == current_user.id)
    if q:
        query = query.where(BotReply.name.ilike(f"%{q}%") | BotReply.keyword.ilike(f"%{q}%"))

    count = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    result = await db.execute(query.order_by(desc(BotReply.created_at)))
    return BotReplyListResponse(bot_replies=result.scalars().all(), total=count)


@router.post("", response_model=BotReplyResponse, status_code=201)
async def create_bot_reply(
    body: BotReplyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    bot = BotReply(user_id=current_user.id, **body.model_dump())
    db.add(bot)
    await db.flush()
    return bot


@router.put("/{bot_id}", response_model=BotReplyResponse)
async def update_bot_reply(
    bot_id: int,
    body: BotReplyUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BotReply).where(BotReply.id == bot_id, BotReply.user_id == current_user.id)
    )
    bot = result.scalar_one_or_none()
    if not bot:
        raise HTTPException(status_code=404, detail="Bot reply not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(bot, field, value)
    return bot


@router.put("/{bot_id}/toggle")
async def toggle_bot_reply(
    bot_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BotReply).where(BotReply.id == bot_id, BotReply.user_id == current_user.id)
    )
    bot = result.scalar_one_or_none()
    if not bot:
        raise HTTPException(status_code=404, detail="Bot reply not found")
    bot.is_active = not bot.is_active
    return {"is_active": bot.is_active}


@router.delete("/{bot_id}")
async def delete_bot_reply(
    bot_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BotReply).where(BotReply.id == bot_id, BotReply.user_id == current_user.id)
    )
    bot = result.scalar_one_or_none()
    if not bot:
        raise HTTPException(status_code=404, detail="Bot reply not found")
    await db.delete(bot)
    return {"message": "Bot reply deleted.", "success": True}
