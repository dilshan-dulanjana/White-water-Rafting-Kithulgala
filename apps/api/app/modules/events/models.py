"""
Event and PromoCode Beanie Document models.
"""
from __future__ import annotations

from datetime import UTC, datetime, date
from enum import StrEnum
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field


class DiscountType(StrEnum):
    PERCENT = "PERCENT"
    FIXED = "FIXED"


class EventStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    ARCHIVED = "ARCHIVED"


class Event(Document):
    title: str
    slug: Indexed(str, unique=True)  # type: ignore[valid-type]
    banner: str = ""
    description: str = ""
    start_date: date
    end_date: date
    discount_type: DiscountType = DiscountType.PERCENT
    discount_value: float = 0.0
    promo_code: str = ""
    package_ids: list[str] = []
    show_on_home: bool = False
    status: EventStatus = EventStatus.ACTIVE
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "events"
        indexes = [
            [("status", 1), ("start_date", 1), ("end_date", 1)],
        ]


class PromoCode(Document):
    code: Indexed(str, unique=True)  # type: ignore[valid-type]
    event_id: Optional[str] = None
    type: DiscountType = DiscountType.PERCENT
    value: float = 0.0
    max_uses: Optional[int] = None
    used: int = 0
    valid_from: date
    valid_to: date
    status: str = "ACTIVE"  # ACTIVE | EXPIRED | DISABLED
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "promo_codes"

