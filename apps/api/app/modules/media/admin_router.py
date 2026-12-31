"""Photo library management."""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.adapters.media.factory import adapter_for, get_media_adapter
from app.core.deps import CONTENT_ROLES, get_or_404, require_roles, trigger_revalidation
from app.core.errors import AppError
from app.core.validators import SafeUrl
from app.modules.audit.service import log_action
from app.modules.media.images import normalise
from app.modules.media.models import Media
from app.modules.media.router import serialize_media
from app.modules.users.models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/media", tags=["admin-media"])
editor = require_roles(*CONTENT_ROLES)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
Folder = Literal["gallery", "packages", "activities", "events", "hero", "blog", "general"]


class MediaUrlIn(BaseModel):
    url: SafeUrl = Field(min_length=1)
    alt: str = Field(default="", max_length=200)
    caption: str = Field(default="", max_length=300)
    folder: Folder = "gallery"
    order: int = 0


class MediaPatch(BaseModel):
    alt: str | None = Field(default=None, max_length=200)
    caption: str | None = Field(default=None, max_length=300)
    folder: Folder | None = None
    order: int | None = None


async def _done(action: str, media_id: str, user: User) -> None:
    await log_action(action, "media", media_id, str(user.id), "admin")
    trigger_revalidation()


@router.get("")
async def list_media(folder: Folder | None = Query(default=None), user: User = Depends(editor)) -> list[dict[str, Any]]:
    query = Media.find(Media.folder == folder) if folder else Media.find_all()
    return [serialize_media(m) for m in await query.sort("+order", "-created_at").to_list()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload(
    file: UploadFile = File(...),
    alt: str = Form(default="", max_length=200),
    caption: str = Form(default="", max_length=300),
    folder: Folder = Form(default="gallery"),
    user: User = Depends(editor),
) -> dict[str, Any]:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise AppError("This photo is over 10 MB. Choose a smaller one.", 413)
    webp, width, height = await run_in_threadpool(normalise, content)
    stored = await get_media_adapter().store(webp, folder, width, height)
    media = Media(
        cloudinary_id=stored.provider_id,
        url=stored.url,
        width=stored.width,
        height=stored.height,
        format=stored.format,
        alt=alt,
        caption=caption,
        folder=folder,
        uploaded_by=str(user.email),
    )
    await media.insert()
    await _done("UPLOAD_MEDIA", str(media.id), user)
    return serialize_media(media)


@router.post("/url", status_code=status.HTTP_201_CREATED)
async def add_by_url(payload: MediaUrlIn, user: User = Depends(editor)) -> dict[str, Any]:
    media = Media(**payload.model_dump(), uploaded_by=str(user.email))
    await media.insert()
    await _done("ADD_MEDIA_URL", str(media.id), user)
    return serialize_media(media)


@router.patch("/{media_id}")
async def update_media(media_id: str, payload: MediaPatch, user: User = Depends(editor)) -> dict[str, Any]:
    media = await get_or_404(Media, media_id, "Photo")
    for field, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(media, field, value)
    await media.save()
    await _done("UPDATE_MEDIA", media_id, user)
    return serialize_media(media)


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(media_id: str, user: User = Depends(editor)) -> None:
    media = await get_or_404(Media, media_id, "Photo")
    if media.cloudinary_id:
        try:
            await adapter_for(media.cloudinary_id).delete(media.cloudinary_id)
        except Exception:  # an orphaned file is harmless; a photo that cannot be removed is not
            logger.exception("Could not delete stored file %s", media.cloudinary_id)
    await media.delete()
    await _done("DELETE_MEDIA", media_id, user)
