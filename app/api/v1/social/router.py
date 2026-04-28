from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.social import Post, PostLike, Comment
from app.schemas.social import (
    PostCreate, PostResponse, PostListResponse,
    CommentCreate, CommentResponse,
)

router = APIRouter(prefix="/social", tags=["Social"])


def _build_comment(comment: Comment, user_map: dict) -> CommentResponse:
    user = user_map.get(comment.user_id)
    replies = [_build_comment(r, user_map) for r in (comment.replies or [])]
    return CommentResponse(
        id=comment.id,
        user_id=comment.user_id,
        user_name=user.full_name if user else None,
        user_avatar=user.avatar_url if user else None,
        content=comment.content,
        parent_comment_id=comment.parent_comment_id,
        created_at=comment.created_at,
        replies=replies,
    )


@router.get("/posts", response_model=PostListResponse)
async def list_posts(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count(Post.id)))).scalar_one()
    result = await db.execute(
        select(Post)
        .options(selectinload(Post.user))
        .order_by(desc(Post.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    posts = result.scalars().all()

    liked_ids: set[int] = set()
    if posts:
        like_result = await db.execute(
            select(PostLike.post_id).where(
                PostLike.user_id == current_user.id,
                PostLike.post_id.in_([p.id for p in posts]),
            )
        )
        liked_ids = {row[0] for row in like_result.all()}

    posts_out = []
    for post in posts:
        data = PostResponse(
            id=post.id,
            user_id=post.user_id,
            user_name=post.user.full_name if post.user else None,
            user_avatar=post.user.avatar_url if post.user else None,
            content=post.content,
            post_type=post.post_type,
            media_url=post.media_url,
            like_count=post.like_count,
            comment_count=post.comment_count,
            is_liked=post.id in liked_ids,
            created_at=post.created_at,
            updated_at=post.updated_at,
        )
        posts_out.append(data)

    return PostListResponse(posts=posts_out, total=total, page=page, per_page=per_page)


@router.post("/posts", response_model=PostResponse, status_code=201)
async def create_post(
    body: PostCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    post = Post(user_id=current_user.id, **body.model_dump())
    db.add(post)
    await db.flush()
    await db.refresh(post)
    return PostResponse(
        id=post.id,
        user_id=post.user_id,
        user_name=current_user.full_name,
        user_avatar=current_user.avatar_url,
        content=post.content,
        post_type=post.post_type,
        media_url=post.media_url,
        like_count=post.like_count,
        comment_count=post.comment_count,
        is_liked=False,
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


@router.delete("/posts/{post_id}")
async def delete_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Post).where(Post.id == post_id, Post.user_id == current_user.id)
    )
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await db.delete(post)
    return {"message": "Post deleted.", "success": True}


@router.post("/posts/{post_id}/like")
async def toggle_like(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    post_result = await db.execute(select(Post).where(Post.id == post_id))
    post = post_result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    like_result = await db.execute(
        select(PostLike).where(PostLike.post_id == post_id, PostLike.user_id == current_user.id)
    )
    existing_like = like_result.scalar_one_or_none()

    if existing_like:
        await db.delete(existing_like)
        post.like_count = max(0, post.like_count - 1)
        liked = False
    else:
        db.add(PostLike(post_id=post_id, user_id=current_user.id))
        post.like_count += 1
        liked = True

    return {"liked": liked, "like_count": post.like_count}


@router.get("/posts/{post_id}/comments", response_model=list[CommentResponse])
async def get_comments(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Comment)
        .where(Comment.post_id == post_id, Comment.parent_comment_id == None)
        .options(
            selectinload(Comment.replies).selectinload(Comment.replies),
        )
        .order_by(Comment.created_at)
    )
    comments = result.scalars().all()

    # Collect all user IDs (top-level + replies)
    all_user_ids: set[int] = set()
    for c in comments:
        all_user_ids.add(c.user_id)
        for r in (c.replies or []):
            all_user_ids.add(r.user_id)
            for rr in (r.replies or []):
                all_user_ids.add(rr.user_id)

    user_map: dict[int, User] = {}
    if all_user_ids:
        ur = await db.execute(select(User).where(User.id.in_(all_user_ids)))
        user_map = {u.id: u for u in ur.scalars().all()}

    return [_build_comment(c, user_map) for c in comments]


@router.post("/posts/{post_id}/comments", response_model=CommentResponse, status_code=201)
async def add_comment(
    post_id: int,
    body: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    post_result = await db.execute(select(Post).where(Post.id == post_id))
    post = post_result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    comment = Comment(post_id=post_id, user_id=current_user.id, **body.model_dump())
    db.add(comment)
    post.comment_count += 1
    await db.flush()
    await db.refresh(comment)

    return CommentResponse(
        id=comment.id,
        user_id=comment.user_id,
        user_name=current_user.full_name,
        user_avatar=current_user.avatar_url,
        content=comment.content,
        parent_comment_id=comment.parent_comment_id,
        created_at=comment.created_at,
        replies=[],
    )
