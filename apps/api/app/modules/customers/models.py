"""Customer accounts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from beanie import Document, Indexed
from pydantic import EmailStr, Field
from pymongo import IndexModel


class Customer(Document):
    name: str
    email: Annotated[EmailStr, Indexed(unique=True)]
    password_hash: str = ""  # empty: record created before accounts existed
    phone: str = ""
    whatsapp: str | None = None
    country: str = ""
    is_local: bool = False
    bookings_count: int = 0
    total_spent: int = 0  # LKR minor units; USD payments are converted when recorded
    failed_logins: int = 0
    locked_until: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "customers"


class PasswordReset(Document):
    """Single-use reset link. Only the hash is stored; MongoDB deletes it after expiry."""

    customer_id: str
    token_hash: Annotated[str, Indexed(unique=True)]
    expires_at: datetime

    class Settings:
        name = "password_resets"
        indexes = [IndexModel([("expires_at", 1)], name="expires_at_ttl", expireAfterSeconds=0)]
