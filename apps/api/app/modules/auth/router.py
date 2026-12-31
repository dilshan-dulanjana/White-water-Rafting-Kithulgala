"""Staff sign-in: password, optional two-step code, rotating refresh cookie."""

from __future__ import annotations

from typing import Any

import jwt
from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import client_ip, rate_limit
from app.core.security import (
    create_token,
    decode_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.modules.audit.service import log_action
from app.modules.auth import lockout, mfa, sessions
from app.modules.users.models import User, UserStatus

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(sessions.verify_origin)])


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class MfaIn(BaseModel):
    mfa_token: str = Field(max_length=1000)
    code: str = Field(pattern=r"^\d{6}$")


def user_out(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "name": user.name,
        "email": str(user.email),
        "role": user.role.value,
        "mfa_enabled": user.mfa_enabled,
    }


def _token_out(user: User) -> dict[str, Any]:
    return {
        "access_token": create_token(str(user.id), "staff"),
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        "user": user_out(user),
    }


async def _complete(user: User, request: Request, response: Response) -> dict[str, Any]:
    await sessions.start(request, response, "staff", str(user.id))
    await log_action("LOGIN", "user", str(user.id), str(user.id), "admin", ip=client_ip(request))
    return _token_out(user)


@router.post("/login", dependencies=[Depends(rate_limit("staff-login", "10 per minute"))])
async def login(payload: LoginIn, request: Request, response: Response) -> dict[str, Any]:
    user = await User.find_one(User.email == str(payload.email).lower())
    lockout.ensure_not_locked(user)
    if not await verify_password(payload.password, user.password_hash if user else None) or user is None:
        if user:
            await lockout.record_failure(user)
            await log_action("LOGIN_FAILED", "user", str(user.id), ip=client_ip(request))
        raise UnauthorizedError("Wrong email or password")
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("This account is suspended")

    await lockout.record_success(user)
    if password_needs_rehash(user.password_hash):
        await user.set({User.password_hash: await hash_password(payload.password)})
    if user.mfa_enabled:
        return {"mfa_required": True, "mfa_token": create_token(str(user.id), "mfa", minutes=5)}
    return await _complete(user, request, response)


@router.post("/mfa", dependencies=[Depends(rate_limit("staff-mfa", "10 per minute"))])
async def verify_mfa(payload: MfaIn, request: Request, response: Response) -> dict[str, Any]:
    try:
        user_id = decode_token(payload.mfa_token, "mfa")
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("That took too long. Enter your password again.") from exc
    user = await User.get(PydanticObjectId(user_id))
    if user is None or user.status != UserStatus.ACTIVE or not user.mfa_enabled:
        raise UnauthorizedError("Sign in again")
    await mfa.check_code(user, payload.code)
    return await _complete(user, request, response)


@router.post("/refresh", dependencies=[Depends(rate_limit("staff-refresh", "60 per minute"))])
async def refresh(request: Request, response: Response) -> dict[str, Any]:
    user = await User.get(PydanticObjectId(await sessions.rotate(request, response, "staff")))
    if user is None or user.status != UserStatus.ACTIVE:
        raise UnauthorizedError("Account unavailable")
    return _token_out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response) -> None:
    await sessions.end(request, response, "staff")
