from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.review import Review
from app.schemas.review import ReviewCreate, ReviewResponse, ReviewListResponse

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.get("", response_model=ReviewListResponse)
async def list_reviews(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count(Review.id)))).scalar_one()
    avg = (await db.execute(select(func.avg(Review.rating)))).scalar_one() or 0.0

    result = await db.execute(
        select(Review).order_by(desc(Review.created_at)).offset((page - 1) * per_page).limit(per_page)
    )
    reviews = result.scalars().all()

    reviews_out = []
    for r in reviews:
        data = ReviewResponse.model_validate(r)
        if r.user:
            data.user_name = r.user.full_name
            data.user_avatar = r.user.avatar_url
        reviews_out.append(data)

    return ReviewListResponse(reviews=reviews_out, average_rating=round(float(avg), 1), total=total)


@router.post("", response_model=ReviewResponse, status_code=201)
async def create_review(
    body: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    review = Review(user_id=current_user.id, **body.model_dump())
    db.add(review)
    await db.flush()
    return review
