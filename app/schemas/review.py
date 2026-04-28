from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import datetime


class ReviewCreate(BaseModel):
    review_text: Optional[str] = None
    rating: int

    @field_validator("rating")
    @classmethod
    def rating_range(cls, v):
        if not 1 <= v <= 5:
            raise ValueError("Rating must be between 1 and 5")
        return v


class ReviewResponse(BaseModel):
    id: int
    user_id: int
    user_name: Optional[str] = None
    user_avatar: Optional[str] = None
    review_text: Optional[str]
    rating: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ReviewListResponse(BaseModel):
    reviews: List[ReviewResponse]
    average_rating: float
    total: int
