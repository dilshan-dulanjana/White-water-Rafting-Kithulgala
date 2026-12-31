"""Authentication, role guards and the landing-page revalidation hook."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

import httpx
import jwt
from beanie import Document, PydanticObjectId
from fastapi import Header

from app.core.config import settings
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import TokenKind, decode_token
from app.modules.users.models import User, UserRole, UserStatus

logger = logging.getLogger(__name__)

ADMIN_ROLES = (UserRole.SUPER_ADMIN, UserRole.ADMIN)
CONTENT_ROLES = (*ADMIN_ROLES, UserRole.CONTENT_EDITOR)
BOOKING_ROLES = (*ADMIN_ROLES, UserRole.BOOKING_AGENT)


def bearer_subject(authorization: str | None, kind: TokenKind) -> PydanticObjectId:
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError("Sign in to continue")
    try:
        subject = decode_token(authorization.removeprefix("Bearer ").strip(), kind)
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Your session has expired. Sign in again.") from exc
    if not PydanticObjectId.is_valid(subject):
        raise UnauthorizedError("Sign in to continue")
    return PydanticObjectId(subject)


async def get_current_user(authorization: str | None = Header(default=None)) -> User:
    user = await User.get(bearer_subject(authorization, "staff"))
    if user is None:
        raise UnauthorizedError("Sign in to continue")
    # Read from the database every time, so suspension and role changes apply at once.
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("This account is suspended")
    return user


def require_roles(*roles: UserRole) -> Callable[..., Awaitable[User]]:
    async def guard(authorization: str | None = Header(default=None)) -> User:
        user = await get_current_user(authorization)
        if user.role not in roles:
            raise ForbiddenError("Your role does not allow this")
        return user

    return guard


async def get_or_404[D: Document](model: type[D], doc_id: str, label: str) -> D:
    doc = await model.get(PydanticObjectId(doc_id)) if PydanticObjectId.is_valid(doc_id) else None
    if doc is None:
        raise NotFoundError(f"{label} not found")
    return doc


_background: set[asyncio.Task[None]] = set()  # strong refs: the loop only keeps weak ones


async def _send_revalidation(tags: list[str]) -> None:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.post(
                settings.WEB_REVALIDATE_URL,
                json={"tags": tags},
                headers={"x-revalidate-secret": settings.REVALIDATE_SECRET},
            )
        if res.status_code >= 400:
            logger.warning("Revalidation returned %s", res.status_code)
    except httpx.HTTPError as exc:
        logger.warning("Revalidation failed: %s", exc)


def trigger_revalidation(tags: list[str] | None = None) -> None:
    """Fire-and-forget: the public site shows admin edits within seconds."""
    if not settings.WEB_REVALIDATE_URL:
        return
    task = asyncio.create_task(_send_revalidation(tags or ["content"]))
    _background.add(task)
    task.add_done_callback(_background.discard)
