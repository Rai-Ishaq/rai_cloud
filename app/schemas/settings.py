from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class SettingsUpdate(BaseModel):
    notifications_enabled: Optional[bool] = None


class SettingsResponse(BaseModel):
    webhook_url: Optional[str]
    webhook_token: Optional[str]
    facebook_connected: bool
    notifications_enabled: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class DashboardStatsResponse(BaseModel):
    total_contacts: int
    total_messages: int
    active_campaigns: int
    completed_campaigns: int
    unread_messages: int
    total_conversations: int
    subscription_status: Optional[str]
    subscription_plan: Optional[str]
    days_remaining: Optional[int]
