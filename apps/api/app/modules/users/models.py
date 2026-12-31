"""Staff accounts and sign-in sessions."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal

from beanie import Document, Indexed
from pydantic import EmailStr, Field
from pymongo import IndexModel


class UserRole(StrEnum):
    SUPER_ADMIN = "SUPER_ADMIN"  # system administrator
    ADMIN = "ADMIN"  # runs the rafting center
    CONTENT_EDITOR = "CONTENT_EDITOR"
    BOOKING_AGENT = "BOOKING_AGENT"


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class User(Document):
    name: str
    email: Annotated[EmailStr, Indexed(unique=True)]
    password_hash: str
    role: UserRole = UserRole.BOOKING_AGENT
    status: UserStatus = UserStatus.ACTIVE
    mfa_enabled: bool = False
    mfa_secret_enc: str | None = None  # encrypted TOTP secret; set but not enabled during setup
    mfa_last_step: int = 0  # last accepted 30 s time step, so a code works only once
    failed_logins: int = 0
    locked_until: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "users"


class Session(Document):
    """One refresh token. Rotation creates a new document in the same family."""

    user_id: str
    kind: Literal["staff", "customer"] = "staff"
    token_hash: Annotated[str, Indexed(unique=True)]
    family: str
    ip: str = ""
    user_agent: str = ""
    expires_at: datetime
    revoked_at: datetime | None = None
    rotated_at: datetime | None = None  # set only when revoked by normal rotation
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "sessions"
        indexes = [
            IndexModel([("expires_at", 1)], name="expires_at_ttl", expireAfterSeconds=0),
            IndexModel([("family", 1)], name="family"),
            IndexModel([("user_id", 1), ("kind", 1)], name="user_kind"),
        ]
