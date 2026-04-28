from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.campaign import CampaignStatus


class CampaignCreate(BaseModel):
    name: str
    message: str
    contact_ids: List[int]
    template_id: Optional[int] = None
    scheduled_at: Optional[datetime] = None


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    message: Optional[str] = None
    contact_ids: Optional[List[int]] = None
    scheduled_at: Optional[datetime] = None


class CampaignResponse(BaseModel):
    id: int
    name: str
    message: str
    status: CampaignStatus
    scheduled_at: Optional[datetime]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    total_count: int
    sent_count: int
    delivered_count: int
    read_count: int
    failed_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CampaignListResponse(BaseModel):
    campaigns: List[CampaignResponse]
    total: int
    page: int
    per_page: int
