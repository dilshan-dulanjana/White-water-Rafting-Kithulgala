"""
Customer and Consent Beanie Document models.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from beanie import Document, Indexed
from pydantic import EmailStr, Field


class Customer(Document):
    name: str
    email: Indexed(EmailStr, unique=True)  # type: ignore[valid-type]
    password_hash: str = ""
    phone: str = ""
    whatsapp: Optional[str] = None  # E.164 format e.g. +94770000000
    country: str = ""
    is_local: bool = False
    tags: list[str] = []
    bookings_count: int = 0
    total_spent: int = 0  # minor units
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "customers"


class Consent(Document):
    """
    Immutable opt-in/opt-out audit trail per customer per channel.
    Required for WhatsApp Business API and GDPR compliance.
    """
    customer_id: str
    channel: str  # whatsapp | email | sms
    opt_in: bool
    text_version: str = ""  # the exact consent text the user agreed to
    ip: str = ""
    source: str = ""  # e.g. "booking_form"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "consents"
        indexes = [
            [("customer_id", 1), ("channel", 1), ("timestamp", -1)],
        ]

