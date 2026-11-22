"""Public media router – gallery images sorted by order."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.modules.media.models import Media

router = APIRouter(prefix="/media", tags=["media"])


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
async def list_media(folder: str | None = Query(default=None)) -> list[dict[str, Any]]:
    query = Media.find(Media.folder == folder) if folder else Media.find_all()
    items = await query.sort("+order", "-created_at").to_list()
    return [serialize_media(m) for m in items]
