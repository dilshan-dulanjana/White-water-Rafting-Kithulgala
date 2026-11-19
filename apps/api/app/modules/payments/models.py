"""
Payment Beanie Document model – Phase 2 reserved.
Schema exists but no routes are built. Extension point only.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field


class Payment(Document):
    booking_id: Indexed(str)  # type: ignore[valid-type]
    provider: str = "none"  # none | stripe | payhere | ...
    provider_ref: str = ""
    amount: int = 0  # minor units
    currency: str = "LKR"
    status: str = "PENDING"  # PENDING | CAPTURED | FAILED | REFUNDED
    raw_event_id: Optional[str] = None  # webhook event ID for idempotency
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "payments"

