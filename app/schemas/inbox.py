from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.inbox import MessageType, MessageStatus


class ConversationResponse(BaseModel):
    id: int
    contact_wa_id: str
    contact_name: Optional[str]
    contact_phone: Optional[str]
    contact_avatar_url: Optional[str]
    last_message: Optional[str]
    last_message_at: Optional[datetime]
    unread_count: int
    is_pinned: bool
    is_favorite: bool
    is_blocked: bool
    is_archived: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationListResponse(BaseModel):
    conversations: List[ConversationResponse]
    total: int
    page: int
    per_page: int


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    wa_message_id: Optional[str]
    content: Optional[str]
    msg_type: MessageType
    media_url: Optional[str]
    media_mime_type: Optional[str]
    media_filename: Optional[str]
    is_from_me: bool
    status: MessageStatus
    quoted_message_id: Optional[int]
    wa_timestamp: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class SendMessageRequest(BaseModel):
    content: str
    msg_type: MessageType = MessageType.text
    quoted_message_id: Optional[int] = None


class SendMediaMessageRequest(BaseModel):
    msg_type: MessageType
    media_url: Optional[str] = None
    caption: Optional[str] = None
    quoted_message_id: Optional[int] = None


class MessageListResponse(BaseModel):
    messages: List[MessageResponse]
    total: int
    page: int
    per_page: int
