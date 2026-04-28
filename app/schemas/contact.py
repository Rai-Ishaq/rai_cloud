from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.contact import ContactTag


class ContactCreate(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    notes: Optional[str] = None
    tag: ContactTag = ContactTag.regular


class ContactUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None
    tag: Optional[ContactTag] = None
    is_active: Optional[bool] = None


class ContactResponse(BaseModel):
    id: int
    name: str
    phone: str
    email: Optional[str]
    notes: Optional[str]
    tag: ContactTag
    is_active: bool
    last_interaction_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ContactListResponse(BaseModel):
    contacts: List[ContactResponse]
    total: int
    page: int
    per_page: int


class ContactImportResponse(BaseModel):
    imported: int
    skipped: int
    errors: List[str]
