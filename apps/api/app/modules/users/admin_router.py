"""Admin users router – manage staff accounts & roles."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr, Field

from app.core.deps import ADMIN_ROLES, require_roles
from app.core.errors import ConflictError, NotFoundError
from app.core.security import hash_password
from app.modules.audit.service import log_action
from app.modules.users.models import User, UserRole, UserStatus

router = APIRouter(prefix="/users", tags=["admin-users"])


class UserCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.CONTENT_EDITOR


class UserPatchIn(BaseModel):
    name: str | None = None
    role: UserRole | None = None
    status: UserStatus | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


def _user_out(u: User) -> dict[str, Any]:
    return {
        "id": str(u.id),
        "name": u.name,
        "email": str(u.email),
        "role": u.role.value,
        "status": u.status.value,
        "created_at": u.created_at.isoformat(),
    }


@router.get("")
async def admin_list_users(user: User = Depends(require_roles(*ADMIN_ROLES))) -> list[dict[str, Any]]:
    users = await User.find_all().sort("-created_at").to_list()
    return [_user_out(u) for u in users]


@router.post("", status_code=status.HTTP_201_CREATED)
async def admin_create_user(
    payload: UserCreateIn, user: User = Depends(require_roles(*ADMIN_ROLES))
) -> dict[str, Any]:
    email = str(payload.email).lower()
    if await User.find_one(User.email == email):
        raise ConflictError("A user with this email already exists")
    new_user = User(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        status=UserStatus.ACTIVE,
    )
    await new_user.insert()
    await log_action("CREATE_USER", "user", str(new_user.id), str(user.id), "admin")
    return _user_out(new_user)


@router.patch("/{user_id}")
async def admin_update_user(
    user_id: str,
    payload: UserPatchIn,
    actor: User = Depends(require_roles(*ADMIN_ROLES)),
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(user_id):
        raise NotFoundError("User not found")
    target = await User.get(PydanticObjectId(user_id))
    if target is None:
        raise NotFoundError("User not found")
    data = payload.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        target.password_hash = hash_password(data.pop("password"))
    for k, v in data.items():
        setattr(target, k, v)
    target.updated_at = datetime.now(UTC)
    await target.save()
    await log_action("UPDATE_USER", "user", str(target.id), str(actor.id), "admin")
    return _user_out(target)
