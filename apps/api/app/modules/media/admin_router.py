"""Admin media router – upload via Cloudinary, register external URL, patch & delete."""
from __future__ import annotations

from typing import Any

import httpx
from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, Field

from app.adapters.media.cloudinary import CloudinaryMediaAdapter
from app.core.deps import CONTENT_ROLES, require_roles, trigger_revalidation
from app.core.errors import AppError, NotFoundError
from app.modules.media.models import Media
from app.modules.media.router import serialize_media
from app.modules.users.models import User

router = APIRouter(prefix="/media", tags=["admin-media"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


class MediaUrlIn(BaseModel):
    url: str = Field(min_length=5, max_length=2000)
    alt: str = ""
    caption: str = ""
    folder: str = "gallery"
    order: int = 0


class MediaPatch(BaseModel):
    alt: str | None = None
    caption: str | None = None
    folder: str | None = None
    order: int | None = None


@router.get("")
async def admin_list_media(
    folder: str | None = Query(default=None),
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    query = Media.find(Media.folder == folder) if folder else Media.find_all()
    items = await query.sort("+order", "-created_at").to_list()
    return [serialize_media(m) for m in items]


@router.post("", status_code=status.HTTP_201_CREATED)
async def admin_upload_media(
    file: UploadFile = File(...),
    alt: str = Form(default=""),
    caption: str = Form(default=""),
    folder: str = Form(default="gallery"),
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> dict[str, Any]:
    if not (file.content_type or "").startswith("image/"):
        raise AppError("Only image files are allowed", status.HTTP_400_BAD_REQUEST)
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise AppError("Image exceeds 10 MB limit", status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)

    adapter = CloudinaryMediaAdapter()
    signed = adapter.sign_upload(folder=f"kithulgala/{folder}")
    upload_url = f"https://api.cloudinary.com/v1_1/{signed.cloud_name}/image/upload"
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            upload_url,
            data={
                "api_key": signed.api_key,
                "timestamp": str(signed.timestamp),
                "signature": signed.signature,
                "folder": signed.folder,
            },
            files={"file": (file.filename or "upload.jpg", content, file.content_type)},
        )
    if res.status_code >= 400:
        raise AppError("Cloudinary upload failed – check credentials or use URL upload", 502)

    body = res.json()
    media = Media(
        cloudinary_id=body.get("public_id", ""),
        url=body["secure_url"],
        width=int(body.get("width", 0)),
        height=int(body.get("height", 0)),
        format=str(body.get("format", "")),
        alt=alt or (file.filename or ""),
        caption=caption,
        folder=folder,
        uploaded_by=str(user.email),
    )
    await media.insert()
    trigger_revalidation(["content"])
    return serialize_media(media)


@router.post("/url", status_code=status.HTTP_201_CREATED)
async def admin_register_media_url(
    payload: MediaUrlIn,
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> dict[str, Any]:
    media = Media(
        cloudinary_id="",
        url=payload.url,
        alt=payload.alt,
        caption=payload.caption,
        folder=payload.folder,
        order=payload.order,
        uploaded_by=str(user.email),
    )
    await media.insert()
    trigger_revalidation(["content"])
    return serialize_media(media)


@router.patch("/{media_id}")
async def admin_update_media(
    media_id: str,
    payload: MediaPatch,
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(media_id):
        raise NotFoundError("Media not found")
    media = await Media.get(PydanticObjectId(media_id))
    if media is None:
        raise NotFoundError("Media not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(media, k, v)
    await media.save()
    trigger_revalidation(["content"])
    return serialize_media(media)


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_media(
    media_id: str,
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> None:
    if not PydanticObjectId.is_valid(media_id):
        raise NotFoundError("Media not found")
    media = await Media.get(PydanticObjectId(media_id))
    if media is None:
        raise NotFoundError("Media not found")
    if media.cloudinary_id:
        try:
            await CloudinaryMediaAdapter().delete(media.cloudinary_id)
        except Exception:  # noqa: BLE001, S110
            pass
    await media.delete()
    trigger_revalidation(["content"])
