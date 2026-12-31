"""Refresh-token sessions shared by staff and customers.

The browser holds a random refresh token in an HttpOnly cookie; the database holds only
its SHA-256. Each refresh rotates the token. Presenting an already-rotated token means it
was copied, so the whole family is revoked.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Literal

from beanie import PydanticObjectId
from fastapi import Request, Response
from pymongo import ReturnDocument

from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import client_ip
from app.core.security import generate_token, hash_token
from app.core.time import utcnow
from app.modules.users.models import Session

Kind = Literal["staff", "customer"]

COOKIES: dict[Kind, tuple[str, str]] = {
    "staff": ("kr_refresh", "/api/v1/auth"),
    "customer": ("kr_customer", "/api/v1/customer-auth"),
}
# Two tabs can refresh with the same cookie at the same moment. Within this window a
# just-rotated token is treated as that race, not as theft.
ROTATION_GRACE = timedelta(seconds=20)


def verify_origin(request: Request) -> None:
    """CSRF defence for cookie-authenticated endpoints, on top of SameSite."""
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in settings.CORS_ORIGINS:
        raise ForbiddenError("Origin not allowed")


def _cookie_options(kind: Kind) -> dict[str, Any]:
    name, path = COOKIES[kind]
    options: dict[str, Any] = {
        "key": name,
        "path": path,
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
    }
    if settings.COOKIE_DOMAIN and settings.COOKIE_DOMAIN != "localhost":
        options["domain"] = settings.COOKIE_DOMAIN
    return options


def set_cookie(response: Response, kind: Kind, raw: str) -> None:
    response.set_cookie(value=raw, max_age=settings.REFRESH_TOKEN_DAYS * 86400, **_cookie_options(kind))


def clear_cookie(response: Response, kind: Kind) -> None:
    response.delete_cookie(**_cookie_options(kind))


async def start(request: Request, response: Response, kind: Kind, user_id: str, family: str = "") -> None:
    raw = generate_token(48)
    await Session(
        user_id=user_id,
        kind=kind,
        token_hash=hash_token(raw),
        family=family or generate_token(16),
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent", "")[:250],
        expires_at=utcnow() + timedelta(days=settings.REFRESH_TOKEN_DAYS),
    ).insert()
    set_cookie(response, kind, raw)


async def rotate(request: Request, response: Response, kind: Kind) -> str:
    """Validate and rotate the refresh cookie; returns the user/customer id."""
    raw = request.cookies.get(COOKIES[kind][0])
    if not raw:
        raise UnauthorizedError("You are signed out")
    now = utcnow()
    session = await Session.find_one(Session.token_hash == hash_token(raw), Session.kind == kind)
    if session is None or session.expires_at < now or not PydanticObjectId.is_valid(session.user_id):
        raise UnauthorizedError("Your session has ended. Sign in again.")

    # Atomic claim: exactly one concurrent request wins the rotation.
    claimed = await Session.get_pymongo_collection().find_one_and_update(
        {"_id": session.id, "revoked_at": None},
        {"$set": {"revoked_at": now, "rotated_at": now}},
        return_document=ReturnDocument.AFTER,
    )
    if claimed is None:
        current = await Session.get(session.id)
        in_grace = (
            current is not None and current.rotated_at is not None and (now - current.rotated_at < ROTATION_GRACE)
        )
        if not in_grace:
            await revoke_family(session.family)
            raise UnauthorizedError("Your session has ended. Sign in again.")
    await start(request, response, kind, session.user_id, session.family)
    return session.user_id


async def revoke_family(family: str) -> None:
    # rotated_at is cleared so a revoked token can never slip through the grace window.
    await Session.get_pymongo_collection().update_many(
        {"family": family}, {"$set": {"revoked_at": utcnow(), "rotated_at": None}}
    )


async def end(request: Request, response: Response, kind: Kind) -> None:
    raw = request.cookies.get(COOKIES[kind][0])
    if raw:
        session = await Session.find_one(Session.token_hash == hash_token(raw), Session.kind == kind)
        if session:
            await revoke_family(session.family)
    clear_cookie(response, kind)


async def revoke_all(kind: Kind, user_id: str) -> None:
    """After a password change, suspension or reset: sign out everywhere."""
    await Session.get_pymongo_collection().update_many(
        {"kind": kind, "user_id": user_id}, {"$set": {"revoked_at": utcnow(), "rotated_at": None}}
    )
