"""Dates or departure times closed by staff."""

from __future__ import annotations

import datetime as dt

from beanie import Document
from pydantic import Field
from pymongo import IndexModel


class BlockedSlot(Document):
    date: dt.date
    slot: str = "ALL"  # "ALL" closes the whole day
    reason: str = ""
    created_by: str = ""
    created_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.UTC))

    class Settings:
        name = "blocked_slots"
        indexes = [IndexModel([("date", 1), ("slot", 1)], name="date_slot")]
