"""Auth router – login, rotating refresh cookie, logout."""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from beanie import PydanticObjectId
from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import rate_limit
from app.core.security import (
    create_access_token,
    generate_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.modules.audit.service import log_action
from app.modules.users.models import Session, User, UserStatus

router = APIRouter(prefix="/auth", tags=["auth"])
_login_limiter = rate_limit("10 per minute")

REFRESH_COOKIE_NAME = "kr_refresh"
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


def _hash_refresh(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _user_out(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "name": user.name,
        "email": str(user.email),
        "role": user.role.value,
    }


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    samesite: Literal["lax", "strict", "none"] = (
        settings.COOKIE_SAMESITE.lower()  # type: ignore[assignment]
        if settings.COOKIE_SAMESITE.lower() in ("lax", "strict", "none")
        else "lax"
    )
    cookie_kwargs: dict[str, Any] = {
        "key": REFRESH_COOKIE_NAME,
        "value": raw_token,
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": samesite,
        "path": "/api/v1/auth",
        "max_age": settings.REFRESH_TOKEN_DAYS * 86400,
    }
    if settings.COOKIE_DOMAIN and settings.COOKIE_DOMAIN != "localhost":
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN
    response.set_cookie(**cookie_kwargs)


def _clear_refresh_cookie(response: Response) -> None:
    cookie_kwargs: dict[str, Any] = {"key": REFRESH_COOKIE_NAME, "path": "/api/v1/auth"}
    if settings.COOKIE_DOMAIN and settings.COOKIE_DOMAIN != "localhost":
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN
    response.delete_cookie(**cookie_kwargs)


@router.post("/login")
async def login(
    payload: LoginIn,
    request: Request,
    response: Response,
    _: None = Depends(_login_limiter),
) -> dict[str, Any]:
    now = datetime.now(UTC)
    user = await User.find_one(User.email == str(payload.email).lower())
    if user is None:
        raise UnauthorizedError("Invalid email or password")

    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("Account is suspended")

    if user.locked_until and user.locked_until > now:
        mins = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        raise UnauthorizedError(f"Account temporarily locked. Try again in {mins} minute(s).")

    if not verify_password(payload.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            user.failed_logins = 0
        user.updated_at = now
        await user.save()
        raise UnauthorizedError("Invalid email or password")

    # Successful login
    user.failed_logins = 0
    user.locked_until = None
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    user.updated_at = now
    await user.save()

    raw_refresh = generate_token(48)
    family = generate_token(16)
    session = Session(
        user_id=str(user.id),
        token_hash=_hash_refresh(raw_refresh),
        family=family,
        ip=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", "")[:250],
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_DAYS),
    )
    await session.insert()

    access_token = create_access_token({"sub": str(user.id), "role": user.role.value})
    _set_refresh_cookie(response, raw_refresh)

    await log_action(
        action="LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=str(user.id),
        actor_type="admin",
        ip=request.client.host if request.client else "",
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        "user": _user_out(user),
    }


@router.post("/refresh")
async def refresh_token(
    request: Request,
    response: Response,
    kr_refresh: str | None = Cookie(default=None),
) -> dict[str, Any]:
    if not kr_refresh:
        raise UnauthorizedError("Missing refresh token")

    now = datetime.now(UTC)
    token_hash = _hash_refresh(kr_refresh)
    session = await Session.find_one(Session.token_hash == token_hash)
    if session is None:
        _clear_refresh_cookie(response)
        raise UnauthorizedError("Invalid refresh session")

    if session.revoked_at is not None:
        # Refresh token reuse detected – revoke entire family
        await Session.find(Session.family == session.family).update({"$set": {"revoked_at": now}})
        _clear_refresh_cookie(response)
        raise UnauthorizedError("Session revoked due to token reuse")

    if session.expires_at < now:
        _clear_refresh_cookie(response)
        raise UnauthorizedError("Refresh token expired")

    if not PydanticObjectId.is_valid(session.user_id):
        raise UnauthorizedError("Invalid user reference")

    user = await User.get(PydanticObjectId(session.user_id))
    if user is None or user.status != UserStatus.ACTIVE:
        _clear_refresh_cookie(response)
        raise UnauthorizedError("Account unavailable")

    # Rotate refresh token
    session.revoked_at = now
    await session.save()

    new_raw = generate_token(48)
    new_session = Session(
        user_id=str(user.id),
        token_hash=_hash_refresh(new_raw),
        family=session.family,
        ip=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", "")[:250],
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_DAYS),
    )
    await new_session.insert()

    access_token = create_access_token({"sub": str(user.id), "role": user.role.value})
    _set_refresh_cookie(response, new_raw)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        "user": _user_out(user),
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def logout(
    response: Response,
    kr_refresh: str | None = Cookie(default=None),
) -> None:
    if kr_refresh:
        token_hash = _hash_refresh(kr_refresh)
        session = await Session.find_one(Session.token_hash == token_hash)
        if session and session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
            await session.save()
    _clear_refresh_cookie(response)
