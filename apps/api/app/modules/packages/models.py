"""
Package, Category and SlotInventory Beanie Document models.
"""
from __future__ import annotations

from datetime import UTC, datetime, date
from enum import StrEnum
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field


class PackageStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class DifficultyLevel(StrEnum):
    EASY = "EASY"
    MODERATE = "MODERATE"
    HARD = "HARD"
    EXTREME = "EXTREME"


class AudienceType(StrEnum):
    LOCAL = "LOCAL"
    FOREIGN = "FOREIGN"


class AgeGroup(StrEnum):
    ADULT = "ADULT"
    CHILD = "CHILD"


class PricingTier(Field):  # type: ignore[misc]
    audience: AudienceType
    age_group: AgeGroup
    currency: str  # ISO 4217
    amount: int  # minor units (e.g. cents / LKR)


class SeasonalPricing(Field):  # type: ignore[misc]
    name: str
    start_month: int
    end_month: int
    multiplier: float = 1.0


class ImageRef(Field):  # type: ignore[misc]
    media_id: str
    url: str
    alt: str = ""


class SEOMeta(Field):  # type: ignore[misc]
    title: str = ""
    description: str = ""
    keywords: str = ""
    og_image: str = ""


class Category(Document):
    name: str
    slug: Indexed(str, unique=True)  # type: ignore[valid-type]
    type: str  # package | blog | video
    parent_id: Optional[str] = None
    order: int = 0
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "categories"


class Package(Document):
    title: str
    slug: Indexed(str, unique=True)  # type: ignore[valid-type]
    category_ids: list[str] = []
    summary: str = ""
    description_html: str = ""
    duration_minutes: int = 120
    difficulty: DifficultyLevel = DifficultyLevel.MODERATE
    min_age: int = 12
    capacity_per_slot: int = 20
    slots: list[str] = []  # e.g. ["08:00", "12:00", "15:00"]
    pricing: list[dict] = []  # list[PricingTier]
    seasonal_pricing: list[dict] = []
    inclusions: list[str] = []
    exclusions: list[str] = []
    itinerary: list[str] = []
    images: list[dict] = []  # list[ImageRef]
    youtube_urls: list[str] = []
    seo: dict = Field(default_factory=dict)  # SEOMeta
    status: PackageStatus = PackageStatus.DRAFT
    order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "packages"
        indexes = [
            [("status", 1)],
            [("category_ids", 1)],
        ]


class SlotInventory(Document):
    """
    Tracks capacity, booked count, and held count per package/date/slot.
    Atomic increments prevent overbooking even under concurrent requests.
    """
    package_id: str
    date: date
    slot: str  # e.g. "08:00"
    capacity: int
    booked: int = 0
    held: int = 0
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "slot_inventory"
        indexes = [
            [("package_id", 1), ("date", 1), ("slot", 1)],  # unique enforced at app level
        ]

