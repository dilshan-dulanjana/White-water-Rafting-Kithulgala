"""YouTube video management."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.crud import published
from app.core.deps import CONTENT_ROLES, get_or_404, require_roles
from app.core.errors import UnprocessableError
from app.core.validators import SafeUrl
from app.modules.media.models import Video
from app.modules.users.models import User
from app.modules.videos.router import serialize_video

router = APIRouter(prefix="/videos", tags=["admin-videos"])
editor = require_roles(*CONTENT_ROLES)

_YOUTUBE_ID = re.compile(
    r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])"
)


class VideoIn(BaseModel):
    youtube_url: SafeUrl
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    is_featured: bool = True
    order: int = 0


@router.get("")
async def list_videos(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [serialize_video(v) for v in await Video.find_all().sort("+order", "-created_at").to_list()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_video(payload: VideoIn, user: User = Depends(editor)) -> dict[str, Any]:
    match = _YOUTUBE_ID.match(payload.youtube_url)
    if match is None:
        raise UnprocessableError("Paste the link of one YouTube video")
    video_id = match.group(1)
    video = Video(
        **payload.model_dump(),
        youtube_id=video_id,
        thumbnail_url=f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
    )
    await video.insert()
    await published("CREATE_VIDEO", "video", video.id, user)
    return serialize_video(video)


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(video_id: str, user: User = Depends(editor)) -> None:
    video = await get_or_404(Video, video_id, "Video")
    await video.delete()
    await published("DELETE_VIDEO", "video", video_id, user)
