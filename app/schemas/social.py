from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.social import PostType


class PostCreate(BaseModel):
    content: str
    post_type: PostType = PostType.text
    media_url: Optional[str] = None


class CommentCreate(BaseModel):
    content: str
    parent_comment_id: Optional[int] = None


class CommentResponse(BaseModel):
    id: int
    user_id: int
    user_name: Optional[str] = None
    user_avatar: Optional[str] = None
    content: str
    parent_comment_id: Optional[int]
    created_at: datetime
    replies: List["CommentResponse"] = []

    model_config = {"from_attributes": True}


CommentResponse.model_rebuild()


class PostResponse(BaseModel):
    id: int
    user_id: int
    user_name: Optional[str] = None
    user_avatar: Optional[str] = None
    content: str
    post_type: PostType
    media_url: Optional[str]
    like_count: int
    comment_count: int
    is_liked: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PostListResponse(BaseModel):
    posts: List[PostResponse]
    total: int
    page: int
    per_page: int
