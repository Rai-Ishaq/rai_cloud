from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
import os, uuid, shutil

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.template import Template
from app.schemas.template import TemplateCreate, TemplateUpdate, TemplateResponse, TemplateListResponse
from app.config import settings

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.post("/upload-media")
async def upload_template_media(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    ext = os.path.splitext(file.filename or "file.bin")[1].lower()
    filename = f"{uuid.uuid4()}{ext}"
    path = os.path.join(settings.UPLOAD_DIR, "templates", filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    mime = file.content_type or ""
    if "image" in mime or ext in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        media_type = "image"
    elif "video" in mime or ext in (".mp4", ".mov", ".avi", ".mkv"):
        media_type = "video"
    elif "audio" in mime or ext in (".mp3", ".wav", ".aac", ".m4a", ".ogg"):
        media_type = "audio"
    else:
        media_type = "document"

    base_url = f"http://{settings.FACEBOOK_OAUTH_REDIRECT_URI.split('//')[1].split('/')[0]}"
    url = f"{base_url}/uploads/templates/{filename}"
    return {"url": url, "media_type": media_type}


@router.get("", response_model=TemplateListResponse)
async def list_templates(
    q: str = Query(""),
    category: str = Query(""),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Template).where(Template.user_id == current_user.id)
    if q:
        query = query.where(Template.name.ilike(f"%{q}%"))
    if category:
        query = query.where(Template.category == category)

    count = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    result = await db.execute(query.order_by(desc(Template.created_at)))
    return TemplateListResponse(templates=result.scalars().all(), total=count)


@router.post("", response_model=TemplateResponse, status_code=201)
async def create_template(
    body: TemplateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    template = Template(user_id=current_user.id, **body.model_dump())
    db.add(template)
    await db.flush()
    return template


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: int,
    body: TemplateUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Template).where(Template.id == template_id, Template.user_id == current_user.id)
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(template, field, value)
    return template


@router.delete("/{template_id}")
async def delete_template(
    template_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Template).where(Template.id == template_id, Template.user_id == current_user.id)
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    await db.delete(template)
    return {"message": "Template deleted.", "success": True}
