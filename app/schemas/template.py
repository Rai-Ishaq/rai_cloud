from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime
from app.models.template import TemplateCategory, TemplateStatus, TemplateHeaderType


class TemplateCreate(BaseModel):
    name: str
    category: TemplateCategory = TemplateCategory.marketing
    language: str = "en"
    header_type: TemplateHeaderType = TemplateHeaderType.none
    header_content: Optional[str] = None
    body_message: str
    footer: Optional[str] = None
    buttons: Optional[Any] = None


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    body_message: Optional[str] = None
    footer: Optional[str] = None
    buttons: Optional[Any] = None


class TemplateResponse(BaseModel):
    id: int
    name: str
    category: TemplateCategory
    language: str
    header_type: TemplateHeaderType
    header_content: Optional[str]
    body_message: str
    footer: Optional[str]
    buttons: Optional[Any]
    wa_template_id: Optional[str]
    status: TemplateStatus
    use_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TemplateListResponse(BaseModel):
    templates: List[TemplateResponse]
    total: int
