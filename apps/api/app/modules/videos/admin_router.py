"""Admin videos router – YouTube video CRUD."""
from __future__ import annotations

import re
from typing import Any

from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.deps import CONTENT_ROLES, require_roles, trigger_revalidation
from app.core.errors import NotFoundError
from app.modules.media.models import Video
from app.modules.users.models import User
from app.modules.videos.router import serialize_video

router = APIRouter(prefix="/videos", tags=["admin-videos"])

_YT_RE = re.compile(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})")


def _extract_yt_id(url: str) -> str:
    m = _YT_RE.search(url)
    return m.group(1) if m else ""


class VideoIn(BaseModel):
    youtube_url: str = Field(min_length=5, max_length=500)
    title: str = Field(min_length=2, max_length=160)
    description: str = ""
    is_featured: bool = True
    order: int = 0


@router.get("")
async def admin_list_videos(user: User = Depends(require_roles(*CONTENT_ROLES))) -> list[dict[str, Any]]:
    items = await Video.find_all().sort("+order", "-created_at").to_list()
    return [serialize_video(v) for v in items]


@router.post("", status_code=status.HTTP_201_CREATED)
async def admin_create_video(
    payload: VideoIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    yt_id = _extract_yt_id(payload.youtube_url)
    thumb = f"https://img.youtube.com/vi/{yt_id}/hqdefault.jpg" if yt_id else ""
    v = Video(
        youtube_url=payload.youtube_url,
        youtube_id=yt_id,
        title=payload.title,
        description=payload.description,
        thumbnail_url=thumb,
        is_featured=payload.is_featured,
        order=payload.order,
    )
    await v.insert()
    trigger_revalidation(["content"])
    return serialize_video(v)


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_video(
    video_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(video_id):
        raise NotFoundError("Video not found")
    v = await Video.get(PydanticObjectId(video_id))
    if v is None:
        raise NotFoundError("Video not found")
    await v.delete()
    trigger_revalidation(["content"])
