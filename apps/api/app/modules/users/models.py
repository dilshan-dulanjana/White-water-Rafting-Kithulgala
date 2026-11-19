"""
User and Session Beanie Document models.
"""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Optional

from beanie import Document, Indexed
from pydantic import EmailStr, Field


class UserRole(StrEnum):
    SUPER_ADMIN = "SUPER_ADMIN"
    ADMIN = "ADMIN"
    CONTENT_EDITOR = "CONTENT_EDITOR"
    BOOKING_AGENT = "BOOKING_AGENT"


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class User(Document):
    name: str
    email: Indexed(EmailStr, unique=True)  # type: ignore[valid-type]
    password_hash: str
    role: UserRole = UserRole.BOOKING_AGENT
    status: UserStatus = UserStatus.ACTIVE
    mfa_enabled: bool = False
    mfa_secret_enc: Optional[str] = None  # AES-encrypted TOTP secret
    failed_logins: int = 0
    locked_until: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "users"


class Session(Document):
    user_id: str
    token_hash: Indexed(str, unique=True)  # type: ignore[valid-type]
    family: str  # Refresh token family for rotation detection
    ip: str = ""
    user_agent: str = ""
    expires_at: Indexed(datetime)  # type: ignore[valid-type]  # MongoDB TTL index
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "sessions"

