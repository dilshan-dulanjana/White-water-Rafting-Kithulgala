"""AuditLog immutable append-only Beanie Document model."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from beanie import Document
from pydantic import Field


class AuditLog(Document):
    """
    Immutable record of every significant action in the system.
    Never update or delete these; write new entries only.
    """
    actor_id: Optional[str] = None  # user_id or None for system
    actor_type: str = "system"  # system | admin | customer
    action: str  # e.g. "booking.confirmed", "package.updated"
    resource_type: str  # e.g. "booking", "package"
    resource_id: Optional[str] = None
    changes: dict = Field(default_factory=dict)  # {field: {before, after}}
    metadata: dict = Field(default_factory=dict)  # additional context
    ip: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "audit_logs"
        indexes = [
            [("timestamp", -1)],
            [("resource_type", 1), ("resource_id", 1)],
            [("actor_id", 1)],
        ]

