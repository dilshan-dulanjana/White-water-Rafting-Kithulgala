"""Landing-page sections, FAQs, reviews and blog posts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any

from beanie import Document, Indexed
from pydantic import Field
from pymongo import IndexModel


class PostStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class Post(Document):
    title: str
    slug: Annotated[str, Indexed(unique=True)]
    summary: str = ""
    content_html: str = ""
    cover_image: str = ""
    tags: list[str] = Field(default_factory=list)
    author: str = ""
    status: PostStatus = PostStatus.DRAFT
    published_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "posts"


class PageSection(Document):
    """One editable section of the landing page."""

    key: Annotated[str, Indexed(unique=True)]
    data: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_by: str = ""

    class Settings:
        name = "page_sections"


class Faq(Document):
    question: str
    answer: str = ""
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
    rating: int = 5
    comment: str = ""
    package_id: str | None = None
    booking_id: str | None = None  # set when written by a customer after a completed trip
    is_featured: bool = False  # only featured reviews appear on the public site
    is_verified: bool = False
    source: str = "manual"  # manual | booking | google | tripadvisor
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "reviews"
        indexes = [
            IndexModel(
                [("booking_id", 1)],
                name="one_review_per_booking",
                unique=True,
                partialFilterExpression={"booking_id": {"$type": "string"}},
            )
        ]
