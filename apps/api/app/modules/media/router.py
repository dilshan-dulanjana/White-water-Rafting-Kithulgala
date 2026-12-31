"""Public gallery and locally stored files."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.adapters.media.local import local_path
from app.core.errors import NotFoundError
from app.modules.media.models import Media

router = APIRouter(prefix="/media", tags=["media"])
files_router = APIRouter(tags=["media"])


def serialize_media(m: Media) -> dict[str, Any]:
    return {
        "id": str(m.id),
        "url": m.url,
        "alt": m.alt,
        "caption": m.caption,
        "folder": m.folder,
        "order": m.order,
        "width": m.width,
        "height": m.height,
        "created_at": m.created_at.isoformat(),
    }


@router.get("")
async def list_media(folder: str = Query(default="gallery", max_length=40)) -> list[dict[str, Any]]:
    items = await Media.find(Media.folder == folder).sort("+order", "-created_at").limit(200).to_list()
    return [serialize_media(m) for m in items]


@files_router.get("/uploads/{name}", include_in_schema=False)
async def uploaded_file(name: str) -> FileResponse:
    path = local_path(name)
    if path is None or not path.is_file():
        raise NotFoundError("Photo not found")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})
