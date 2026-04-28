from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime
from app.models.bot_reply import MatchType, ReplyType


class BotReplyCreate(BaseModel):
    name: str
    keyword: str
    match_type: MatchType = MatchType.contains
    reply_type: ReplyType = ReplyType.text
    reply_content: Optional[str] = None
    media_url: Optional[str] = None
    interactive_payload: Optional[Any] = None


class BotReplyUpdate(BaseModel):
    name: Optional[str] = None
    keyword: Optional[str] = None
    match_type: Optional[MatchType] = None
    reply_type: Optional[ReplyType] = None
    reply_content: Optional[str] = None
    media_url: Optional[str] = None
    interactive_payload: Optional[Any] = None
    is_active: Optional[bool] = None


class BotReplyResponse(BaseModel):
    id: int
    name: str
    keyword: str
    match_type: MatchType
    reply_type: ReplyType
    reply_content: Optional[str]
    media_url: Optional[str]
    interactive_payload: Optional[Any]
    is_active: bool
    trigger_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BotReplyListResponse(BaseModel):
    bot_replies: List[BotReplyResponse]
    total: int
