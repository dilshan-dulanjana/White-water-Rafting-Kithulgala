"""Media, Video, Post, Faq, Review Beanie Document models."""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field


class Media(Document):
    cloudinary_id: str
    url: str
    width: int = 0
    height: int = 0
    format: str = ""
    alt: str = ""
    caption: str = ""
    folder: str = "general"
    order: int = 0
    uploaded_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "media"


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

