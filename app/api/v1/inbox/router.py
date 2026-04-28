from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, desc
from sqlalchemy.orm import selectinload
import os, shutil, uuid

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.inbox import Conversation, Message, MessageStatus
from app.models.whatsapp import WhatsAppAccount
from app.services.whatsapp_service import WhatsAppService
from app.core.security import decrypt_token
from app.schemas.inbox import (
    ConversationResponse, ConversationListResponse,
    MessageResponse, MessageListResponse, SendMessageRequest,
)
from app.config import settings

router = APIRouter(prefix="/inbox", tags=["Inbox"])


# ─── Conversations ────────────────────────────────────────────────────────────

@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: str = Query("", alias="q"),
    filter_type: str = Query("all"),  # all | unread | favorites
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Conversation).where(Conversation.user_id == current_user.id)

    if search:
        query = query.where(
            Conversation.contact_name.ilike(f"%{search}%")
            | Conversation.contact_phone.ilike(f"%{search}%")
        )
    if filter_type == "unread":
        query = query.where(Conversation.unread_count > 0)
    elif filter_type == "favorites":
        query = query.where(Conversation.is_favorite == True)

    # Count
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Paginate
    query = query.order_by(desc(Conversation.last_message_at)).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    conversations = result.scalars().all()

    return ConversationListResponse(
        conversations=conversations,
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/conversations/{conv_id}", response_model=ConversationResponse)
async def get_conversation(
    conv_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.delete("/conversations/{conv_id}")
async def delete_conversation(
    conv_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    await db.delete(conv)
    return {"message": "Conversation deleted.", "success": True}


@router.put("/conversations/{conv_id}/favorite")
async def toggle_favorite(
    conv_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.is_favorite = not conv.is_favorite
    return {"is_favorite": conv.is_favorite}


@router.put("/conversations/{conv_id}/pin")
async def toggle_pin(
    conv_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.is_pinned = not conv.is_pinned
    return {"is_pinned": conv.is_pinned}


@router.put("/conversations/mark-all-read")
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(Conversation)
        .where(Conversation.user_id == current_user.id)
        .values(unread_count=0)
    )
    return {"message": "All conversations marked as read.", "success": True}


# ─── Messages ─────────────────────────────────────────────────────────────────

@router.get("/conversations/{conv_id}/messages", response_model=MessageListResponse)
async def get_messages(
    conv_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Verify conversation belongs to user
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Conversation not found")

    count_result = await db.execute(
        select(func.count(Message.id)).where(Message.conversation_id == conv_id)
    )
    total = count_result.scalar_one()

    msg_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(desc(Message.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    messages = msg_result.scalars().all()

    # Mark conversation as read
    await db.execute(
        update(Conversation)
        .where(Conversation.id == conv_id)
        .values(unread_count=0)
    )

    return MessageListResponse(
        messages=list(reversed(messages)),
        total=total,
        page=page,
        per_page=per_page,
    )


@router.post("/conversations/{conv_id}/messages", response_model=MessageResponse, status_code=201)
async def send_message(
    conv_id: int,
    body: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Get conversation
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Get WhatsApp account
    wa_result = await db.execute(
        select(WhatsAppAccount).where(
            WhatsAppAccount.user_id == current_user.id, WhatsAppAccount.is_active == True
        )
    )
    wa = wa_result.scalar_one_or_none()
    if not wa:
        raise HTTPException(status_code=400, detail="WhatsApp not connected")

    message = await WhatsAppService.send_message(db, wa, conv, body.content)
    return message


@router.post("/conversations/{conv_id}/messages/media", response_model=MessageResponse, status_code=201)
async def send_media_message(
    conv_id: int,
    file: UploadFile = File(...),
    caption: str = "",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Save file
    ext = os.path.splitext(file.filename or "file.bin")[1]
    filename = f"{uuid.uuid4()}{ext}"
    path = os.path.join(settings.UPLOAD_DIR, "media", filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    media_url = f"/uploads/media/{filename}"

    # Determine type
    mime = file.content_type or ""
    if "image" in mime:
        from app.models.inbox import MessageType
        msg_type = MessageType.image
    elif "video" in mime:
        from app.models.inbox import MessageType
        msg_type = MessageType.video
    elif "audio" in mime:
        from app.models.inbox import MessageType
        msg_type = MessageType.audio
    else:
        from app.models.inbox import MessageType
        msg_type = MessageType.document

    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == current_user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    wa_result = await db.execute(
        select(WhatsAppAccount).where(
            WhatsAppAccount.user_id == current_user.id, WhatsAppAccount.is_active == True
        )
    )
    wa = wa_result.scalar_one_or_none()
    if not wa:
        raise HTTPException(status_code=400, detail="WhatsApp not connected")

    from app.services.meta_api_service import MetaAPIService
    from app.core.security import decrypt_token
    token = decrypt_token(wa.fb_access_token)

    # Build full URL for Meta
    base_url = "https://yourdomain.com"
    full_media_url = f"{base_url}{media_url}"

    await MetaAPIService.send_media_message(
        wa.phone_number_id, token, conv.contact_wa_id,
        msg_type.value, full_media_url, caption or None
    )

    from app.models.inbox import Message, MessageStatus
    message = Message(
        conversation_id=conv.id,
        content=caption or None,
        msg_type=msg_type,
        media_url=media_url,
        media_filename=file.filename,
        is_from_me=True,
        status=MessageStatus.sent,
    )
    db.add(message)
    await db.flush()
    return message
