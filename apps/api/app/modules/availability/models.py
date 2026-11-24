"""BlockedSlot model – lets admin manually close a date or specific time slot."""
from __future__ import annotations

from datetime import UTC, date, datetime

from beanie import Document
from pydantic import Field


class BlockedSlot(Document):
    date: date
    slot: str = "ALL"  # "ALL" blocks entire day, or specific slot e.g. "08:00"
    reason: str = ""
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "blocked_slots"
        indexes = [
            [("date", 1), ("slot", 1)],
        ]
