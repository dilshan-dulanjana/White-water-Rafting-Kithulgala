"""Bookable adventure activities."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from beanie import Document, Indexed
from pydantic import Field
from pymongo import IndexModel


class Activity(Document):
    name: str
    slug: Annotated[str, Indexed(unique=True)]
    description: str = ""
    images: list[dict[str, Any]] = Field(default_factory=list)  # [{url, alt}]
    duration_minutes: int = 90
    difficulty: str = "MODERATE"  # EASY | MODERATE | HARD | EXTREME
    price_local: int = 0  # LKR cents per person
    price_foreign: int = 0  # USD cents per person
    is_active: bool = True
    order: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "activities"
        indexes = [IndexModel([("is_active", 1), ("order", 1)])]
