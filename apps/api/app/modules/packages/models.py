"""Rafting packages."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any

from beanie import Document, Indexed
from pydantic import Field
from pymongo import IndexModel


class PackageStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class DifficultyLevel(StrEnum):
    EASY = "EASY"
    MODERATE = "MODERATE"
    HARD = "HARD"
    EXTREME = "EXTREME"


class Package(Document):
    title: str
    slug: Annotated[str, Indexed(unique=True)]
    summary: str = ""
    description_html: str = ""
    duration_minutes: int = 120
    difficulty: DifficultyLevel = DifficultyLevel.MODERATE
    min_age: int = 12
    # [{audience: LOCAL|FOREIGN, age_group: ADULT|CHILD, currency, amount (minor units)}]
    pricing: list[dict[str, Any]] = Field(default_factory=list)
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    itinerary: list[str] = Field(default_factory=list)
    images: list[dict[str, Any]] = Field(default_factory=list)  # [{url, alt}]
    youtube_urls: list[str] = Field(default_factory=list)
    status: PackageStatus = PackageStatus.DRAFT
    order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "packages"
        indexes = [IndexModel([("status", 1), ("order", 1)])]
