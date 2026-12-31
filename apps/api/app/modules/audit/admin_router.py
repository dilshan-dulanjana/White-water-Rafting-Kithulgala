"""Read-only audit trail."""

from __future__ import annotations

from typing import Any

from beanie import PydanticObjectId
from beanie.operators import In
from fastapi import APIRouter, Depends, Query

from app.core.deps import ADMIN_ROLES, require_roles
from app.modules.audit.models import AuditLog
from app.modules.users.models import User

router = APIRouter(prefix="/audit-logs", tags=["admin-audit"])


@router.get("")
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    user: User = Depends(require_roles(*ADMIN_ROLES)),
) -> dict[str, Any]:
    query = AuditLog.find_all()
    total = await query.count()
    logs = await query.sort("-timestamp").skip((page - 1) * page_size).limit(page_size).to_list()
    ids = {PydanticObjectId(e.actor_id) for e in logs if e.actor_type == "admin" and e.actor_id}
    names = {str(u.id): u.name for u in await User.find(In(User.id, list(ids))).to_list()} if ids else {}
    items = [
        {
            **e.model_dump(mode="json", exclude={"id", "revision_id"}),
            "id": str(e.id),
            "actor_name": names.get(e.actor_id or "", ""),
        }
        for e in logs
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}
