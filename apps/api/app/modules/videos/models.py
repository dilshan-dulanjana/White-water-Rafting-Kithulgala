"""Video Beanie Document model."""
from __future__ import annotations

from datetime import UTC, datetime

from beanie import Document
from pydantic import Field


class Video(Document):
    youtube_url: str
    youtube_id: str = ""
    title: str = ""
    description: str = ""
    thumbnail_url: str = ""
    package_ids: list[str] = []
    is_featured: bool = False
    order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "videos"

