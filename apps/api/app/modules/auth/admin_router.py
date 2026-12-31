"""The signed-in staff member's own account: profile, password, two-step verification."""

from __future__ import annotations

from typing import Any

import pyotp
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.core.deps import get_current_user
from app.core.errors import ConflictError, ForbiddenError
from app.core.rate_limit import enforce
from app.core.security import encrypt_field, hash_password, verify_password
from app.core.time import utcnow
from app.modules.audit.service import log_action
from app.modules.auth import mfa, sessions
from app.modules.auth.router import user_out
from app.modules.users.models import User

router = APIRouter(prefix="/me", tags=["admin-me"])


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class CodeIn(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class DisableMfaIn(CodeIn):
    password: str = Field(max_length=128)


async def _require_password(user: User, password: str) -> None:
    await enforce("password-check", "5 per 5 minutes", str(user.id))
    if not await verify_password(password, user.password_hash):
        raise ForbiddenError("Your current password is not correct")


@router.get("")
async def get_me(user: User = Depends(get_current_user)) -> dict[str, Any]:
    return user_out(user)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordIn, request: Request, response: Response, user: User = Depends(get_current_user)
) -> None:
    await _require_password(user, payload.current_password)
    await user.set({User.password_hash: await hash_password(payload.new_password), User.updated_at: utcnow()})
    await sessions.revoke_all("staff", str(user.id))
    await sessions.start(request, response, "staff", str(user.id))  # keep this device signed in
    await log_action("CHANGE_PASSWORD", "user", str(user.id), str(user.id), "admin")


@router.post("/mfa/setup")
async def setup_mfa(user: User = Depends(get_current_user)) -> dict[str, str]:
    if user.mfa_enabled:
        raise ConflictError("Two-step verification is already on")
    secret = pyotp.random_base32()
    await user.set({User.mfa_secret_enc: encrypt_field(secret), User.mfa_last_step: 0})
    uri = pyotp.TOTP(secret).provisioning_uri(name=str(user.email), issuer_name=mfa.ISSUER)
    return {"secret": secret, "otpauth_uri": uri}


@router.post("/mfa/enable")
async def enable_mfa(payload: CodeIn, user: User = Depends(get_current_user)) -> dict[str, Any]:
    if user.mfa_enabled:
        raise ConflictError("Two-step verification is already on")
    await mfa.check_code(user, payload.code)
    await user.set({User.mfa_enabled: True, User.updated_at: utcnow()})
    await log_action("ENABLE_MFA", "user", str(user.id), str(user.id), "admin")
    return user_out(user)


@router.post("/mfa/disable")
async def disable_mfa(payload: DisableMfaIn, user: User = Depends(get_current_user)) -> dict[str, Any]:
    await _require_password(user, payload.password)
    await mfa.check_code(user, payload.code)
    await user.set({User.mfa_enabled: False, User.mfa_secret_enc: None, User.updated_at: utcnow()})
    await log_action("DISABLE_MFA", "user", str(user.id), str(user.id), "admin")
    return user_out(user)
