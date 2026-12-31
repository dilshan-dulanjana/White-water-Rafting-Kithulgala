from __future__ import annotations

from typing import Any

from app.modules.audit.models import AuditLog


async def log_action(
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    actor_id: str | None = None,
    actor_type: str = "system",
    metadata: dict[str, Any] | None = None,
    ip: str = "",
) -> None:
    await AuditLog(
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        actor_id=actor_id,
        actor_type=actor_type,
        metadata=metadata or {},
        ip=ip,
    ).insert()
