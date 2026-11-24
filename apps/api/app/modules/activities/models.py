"""Activity Beanie Document model for multi-activity booking checkout."""
from __future__ import annotations

from datetime import UTC, datetime

from beanie import Document, Indexed
from pydantic import Field


class Activity(Document):
    name: str
    slug: Indexed(str, unique=True)  # type: ignore[valid-type]
    description: str = ""
    images: list[dict] = Field(default_factory=list)  # [{url, alt}]
    duration_minutes: int = 90
    difficulty: str = "MODERATE"  # EASY | MODERATE | HARD | EXTREME
    price_local: int = 450000  # minor units (LKR cents, e.g. 4500.00 -> 450000)
    price_foreign: int = 3500  # minor units (USD cents, e.g. 35.00 -> 3500)
    is_active: bool = True
    order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "activities"
        indexes = [
            [("is_active", 1), ("order", 1)],
        ]
