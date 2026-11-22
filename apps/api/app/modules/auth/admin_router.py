"""Admin auth router – current authenticated user info."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.core.deps import get_current_user
from app.modules.users.models import User

router = APIRouter(tags=["admin-auth"])


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "name": user.name,
        "email": str(user.email),
        "role": user.role.value,
    }
