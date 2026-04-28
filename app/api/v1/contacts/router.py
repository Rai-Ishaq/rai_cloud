from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, delete as sql_delete
import csv, io

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.contact import Contact
from app.models.inbox import Conversation
from app.schemas.contact import (
    ContactCreate, ContactUpdate, ContactResponse,
    ContactListResponse, ContactImportResponse,
)

router = APIRouter(prefix="/contacts", tags=["Contacts"])


def _contact_to_response(c: Contact) -> ContactResponse:
    return ContactResponse(
        id=c.id,
        name=c.name,
        phone=c.phone,
        email=c.email,
        notes=c.notes,
        tag=c.tag,
        is_active=c.is_active,
        last_interaction_at=c.last_interaction_at,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.get("", response_model=ContactListResponse)
async def list_contacts(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    q: str = Query(""),
    tag: str = Query(""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Contact).where(Contact.user_id == current_user.id)
    if q:
        query = query.where(
            Contact.name.ilike(f"%{q}%") | Contact.phone.ilike(f"%{q}%")
        )
    if tag:
        query = query.where(Contact.tag == tag)

    count = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    result = await db.execute(
        query.order_by(desc(Contact.created_at)).offset((page - 1) * per_page).limit(per_page)
    )
    contacts = result.scalars().all()
    return ContactListResponse(
        contacts=[_contact_to_response(c) for c in contacts],
        total=count,
        page=page,
        per_page=per_page,
    )


@router.post("", response_model=ContactResponse, status_code=201)
async def create_contact(
    body: ContactCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    contact = Contact(user_id=current_user.id, **body.model_dump())
    db.add(contact)
    await db.flush()
    await db.refresh(contact)
    return _contact_to_response(contact)


@router.put("/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: int,
    body: ContactUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Contact).where(Contact.id == contact_id, Contact.user_id == current_user.id)
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(contact, field, value)
    await db.flush()
    await db.refresh(contact)
    return _contact_to_response(contact)


@router.delete("/{contact_id}")
async def delete_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Contact).where(Contact.id == contact_id, Contact.user_id == current_user.id)
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    await db.delete(contact)
    return {"message": "Contact deleted.", "success": True}


@router.post("/sync-inbox")
async def sync_inbox_contacts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Auto-create contacts from inbox conversations that don't have a contact yet."""
    conv_result = await db.execute(
        select(Conversation).where(Conversation.user_id == current_user.id)
    )
    conversations = conv_result.scalars().all()

    # Get existing contact phones for this user
    phone_result = await db.execute(
        select(Contact.phone).where(Contact.user_id == current_user.id)
    )
    existing_phones = {row[0] for row in phone_result.all()}

    added = 0
    for conv in conversations:
        phone = conv.contact_phone or conv.contact_wa_id
        if not phone or phone in existing_phones:
            continue
        name = conv.contact_name or phone
        contact = Contact(
            user_id=current_user.id,
            name=name,
            phone=phone,
        )
        db.add(contact)
        existing_phones.add(phone)
        added += 1

    if added:
        await db.flush()

    return {"added": added, "message": f"Synced {added} new contacts from inbox"}


@router.post("/import", response_model=ContactImportResponse)
async def import_contacts(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    text = content.decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(text))

    imported = 0
    skipped = 0
    errors = []

    for i, row in enumerate(reader, start=2):
        name = row.get("name", "").strip()
        phone = row.get("phone", "").strip()
        email = row.get("email", "").strip() or None

        if not name or not phone:
            skipped += 1
            errors.append(f"Row {i}: name and phone are required")
            continue

        contact = Contact(
            user_id=current_user.id,
            name=name,
            phone=phone,
            email=email,
        )
        db.add(contact)
        imported += 1

    await db.flush()
    return ContactImportResponse(imported=imported, skipped=skipped, errors=errors[:10])
