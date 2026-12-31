"""Staff accounts. Super Admin manages everyone; Admin manages editors and booking agents only."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr, Field

from app.core.deps import ADMIN_ROLES, get_or_404, require_roles
from app.core.errors import ConflictError, ForbiddenError
from app.core.security import hash_password
from app.core.time import utcnow
from app.modules.audit.service import log_action
from app.modules.auth.sessions import revoke_all
from app.modules.users.models import User, UserRole, UserStatus

router = APIRouter(prefix="/users", tags=["admin-users"])

_ADMIN_MANAGES = {UserRole.CONTENT_EDITOR, UserRole.BOOKING_AGENT}


class UserCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    role: UserRole = UserRole.CONTENT_EDITOR


class UserPatchIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    role: UserRole | None = None
    status: UserStatus | None = None
    password: str | None = Field(default=None, min_length=12, max_length=128)
    reset_mfa: bool = False


def _may_manage(actor: User, role: UserRole) -> bool:
    return actor.role == UserRole.SUPER_ADMIN or role in _ADMIN_MANAGES


def _user_out(u: User) -> dict[str, Any]:
    return {
        "id": str(u.id),
        "name": u.name,
        "email": str(u.email),
        "role": u.role.value,
        "status": u.status.value,
        "mfa_enabled": u.mfa_enabled,
        "created_at": u.created_at.isoformat(),
    }


@router.get("")
async def list_users(actor: User = Depends(require_roles(*ADMIN_ROLES))) -> list[dict[str, Any]]:
    users = await User.find_all().sort("-created_at").to_list()
    return [_user_out(u) for u in users if u.id == actor.id or _may_manage(actor, u.role)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_user(payload: UserCreateIn, actor: User = Depends(require_roles(*ADMIN_ROLES))) -> dict[str, Any]:
    if not _may_manage(actor, payload.role):
        raise ForbiddenError("Only a Super Admin can create Admin accounts")
    email = str(payload.email).lower()
    if await User.find_one(User.email == email):
        raise ConflictError("Someone already uses this email")
    user = User(name=payload.name, email=email, password_hash=await hash_password(payload.password), role=payload.role)
    await user.insert()
    await log_action("CREATE_USER", "user", str(user.id), str(actor.id), "admin", metadata={"role": payload.role.value})
    return _user_out(user)


@router.patch("/{user_id}")
async def update_user(
    user_id: str, payload: UserPatchIn, actor: User = Depends(require_roles(*ADMIN_ROLES))
) -> dict[str, Any]:
    target = await get_or_404(User, user_id, "Staff member")
    if target.id == actor.id:
        # Prevents self-promotion and locking the last Super Admin out.
        raise ForbiddenError("Change your own details on the My account page")
    if not _may_manage(actor, target.role) or (payload.role and not _may_manage(actor, payload.role)):
        raise ForbiddenError("Only a Super Admin can change this account")

    changed = payload.model_dump(exclude_unset=True, exclude_none=True, exclude={"password", "reset_mfa"})
    for field, value in changed.items():
        setattr(target, field, value)
    if payload.password:
        target.password_hash = await hash_password(payload.password)
        target.failed_logins, target.locked_until = 0, None
    if payload.reset_mfa:
        target.mfa_enabled, target.mfa_secret_enc = False, None
    target.updated_at = utcnow()
    await target.save()
    if payload.password or payload.reset_mfa or payload.status == UserStatus.SUSPENDED:
        await revoke_all("staff", str(target.id))
    await log_action(
        "UPDATE_USER",
        "user",
        str(target.id),
        str(actor.id),
        "admin",
        metadata={
            **{k: str(v) for k, v in changed.items()},
            "password_reset": bool(payload.password),
            "mfa_reset": payload.reset_mfa,
        },
    )
    return _user_out(target)
