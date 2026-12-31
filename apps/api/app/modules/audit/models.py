"""Append-only audit trail."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from beanie import Document
from pydantic import Field
from pymongo import IndexModel


class AuditLog(Document):
    """Never updated or deleted by the application."""

    actor_id: str | None = None  # None: the system
    actor_type: str = "system"  # system | admin | customer
    action: str
    resource_type: str
    resource_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    ip: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "audit_logs"
        indexes = [
            IndexModel([("timestamp", -1)]),
            IndexModel([("resource_type", 1), ("resource_id", 1)]),
            IndexModel([("actor_id", 1)]),
        ]
