"""Admin audit logs router – read-only trail of staff actions."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.core.deps import ADMIN_ROLES, require_roles
from app.modules.audit.models import AuditLog
from app.modules.users.models import User

router = APIRouter(prefix="/audit-logs", tags=["admin-audit"])


@router.get("")
async def admin_list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(require_roles(*ADMIN_ROLES)),
) -> list[dict[str, Any]]:
    logs = await AuditLog.find_all().sort("-timestamp").limit(limit).to_list()
    return [
        {
            "id": str(l.id),
            "actor_id": l.actor_id,
            "actor_type": l.actor_type,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "metadata": l.metadata,
            "ip": l.ip,
            "timestamp": l.timestamp.isoformat(),
        }
        for l in logs
    ]
