"""Public videos router – featured YouTube videos."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.modules.media.models import Video

router = APIRouter(prefix="/videos", tags=["videos"])


def serialize_video(v: Video) -> dict[str, Any]:
    return {
        "id": str(v.id),
        "youtube_url": v.youtube_url,
        "youtube_id": v.youtube_id,
        "title": v.title,
        "description": v.description,
        "thumbnail_url": v.thumbnail_url,
        "is_featured": v.is_featured,
        "order": v.order,
    }


@router.get("")
async def list_videos() -> list[dict[str, Any]]:
    items = await Video.find_all().sort("+order", "-created_at").to_list()
    return [serialize_video(v) for v in items]
