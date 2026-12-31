"""Events and special promotions."""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import Annotated

from beanie import Document, Indexed
from pydantic import Field
from pymongo import IndexModel


class DiscountType(StrEnum):
    PERCENT = "PERCENT"
    FIXED = "FIXED"  # whole rupees; converted for guests paying in USD


class EventStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    ARCHIVED = "ARCHIVED"


class Event(Document):
    title: str
    slug: Annotated[str, Indexed(unique=True)]
    banner: str = ""
    description: str = ""
    start_date: dt.date  # the code works for trips on these dates, inclusive
    end_date: dt.date
    discount_type: DiscountType = DiscountType.PERCENT
    discount_value: float = 0.0
    promo_code: str = ""
    package_ids: list[str] = Field(default_factory=list)  # empty: valid for everything
    show_on_home: bool = False
    status: EventStatus = EventStatus.ACTIVE
    created_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.UTC))
    updated_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.UTC))

    class Settings:
        name = "events"
        indexes = [
            IndexModel([("status", 1), ("start_date", 1), ("end_date", 1)]),
            IndexModel([("promo_code", 1)]),
        ]
