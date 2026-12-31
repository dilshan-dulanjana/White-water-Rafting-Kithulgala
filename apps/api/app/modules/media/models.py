"""Photos and YouTube videos."""

from __future__ import annotations

from datetime import UTC, datetime

from beanie import Document
from pydantic import Field
from pymongo import IndexModel


class Media(Document):
    cloudinary_id: str = ""  # provider id: a Cloudinary public_id, or "local:<file>"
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
        indexes = [IndexModel([("folder", 1), ("order", 1)], name="folder_order")]


class Video(Document):
    youtube_url: str
    youtube_id: str = ""
    title: str = ""
    description: str = ""
    thumbnail_url: str = ""
    is_featured: bool = False
    order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "videos"
