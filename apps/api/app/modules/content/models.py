"""Post, Faq and Review Beanie Document models."""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field


class PostStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class Post(Document):
    title: str
    slug: Indexed(str, unique=True)  # type: ignore[valid-type]
    summary: str = ""
    content_html: str = ""
    cover_image: str = ""
    category_ids: list[str] = []
    tags: list[str] = []
    author: str = ""
    status: PostStatus = PostStatus.DRAFT
    seo: dict = Field(default_factory=dict)
    published_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "posts"


class PageSection(Document):
    """CMS document controlling one section of the public landing page."""
    key: Indexed(str, unique=True)  # type: ignore[valid-type]
    data: dict = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_by: str = ""

    class Settings:
        name = "page_sections"


class Faq(Document):
    question: str
    answer: str = ""
    answer_html: str = ""
    category: str = "general"
    order: int = 0
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "faqs"


class Review(Document):
    customer_name: str
    country: str = ""
    rating: int = 5  # 1-5
    comment: str = ""
    package_id: Optional[str] = None
    is_featured: bool = False
    is_verified: bool = False
    source: str = "manual"  # manual | google | tripadvisor
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "reviews"

