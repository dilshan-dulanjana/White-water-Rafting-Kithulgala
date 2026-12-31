"""Public YouTube videos."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.modules.media.models import Video

router = APIRouter(prefix="/videos", tags=["videos"])


def serialize_video(v: Video) -> dict[str, Any]:
    return {**v.model_dump(mode="json", exclude={"id", "revision_id"}), "id": str(v.id)}


@router.get("")
async def list_videos() -> list[dict[str, Any]]:
    return [serialize_video(v) for v in await Video.find_all().sort("+order", "-created_at").to_list()]
