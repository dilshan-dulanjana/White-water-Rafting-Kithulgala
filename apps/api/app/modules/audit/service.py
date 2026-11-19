"""Audit log service helper – used by all modules."""
from __future__ import annotations

from typing import Optional

from app.modules.audit.models import AuditLog


async def log_action(
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_id: Optional[str] = None,
    actor_type: str = "system",
    changes: Optional[dict] = None,
    metadata: Optional[dict] = None,
    ip: str = "",
) -> None:
    entry = AuditLog(
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        changes=changes or {},
        metadata=metadata or {},
        ip=ip,
    )
    await entry.insert()

