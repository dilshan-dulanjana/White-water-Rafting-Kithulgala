"""Message Beanie Document model (WhatsApp / Email tracking)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from beanie import Document
from pydantic import Field


class Message(Document):
    customer_id: Optional[str] = None
    booking_id: Optional[str] = None
    channel: str  # whatsapp | email
    template_id: str = ""
    direction: str = "outbound"  # outbound | inbound
    status: str = "queued"  # queued | sent | delivered | read | failed
    provider_msg_id: str = ""
    sent_by: Optional[str] = None  # user_id of admin who sent, or None for system
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "messages"
        indexes = [
            [("customer_id", 1), ("timestamp", -1)],
        ]

