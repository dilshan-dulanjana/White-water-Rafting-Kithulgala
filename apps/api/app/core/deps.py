"""
Reusable FastAPI dependencies: JWT auth, RBAC role guards, and ISR revalidation helper.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Callable

import httpx
import jwt
from beanie import PydanticObjectId
from fastapi import Depends, Header

from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.users.models import User, UserRole, UserStatus

logger = logging.getLogger(__name__)


async def get_current_user(
    authorization: str | None = Header(default=None),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError("Missing or invalid authorization header")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Access token expired") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid access token") from exc

    user_id = payload.get("sub")
    if not user_id or not PydanticObjectId.is_valid(str(user_id)):
        raise UnauthorizedError("Invalid token subject")

    user = await User.get(PydanticObjectId(str(user_id)))
    if user is None:
        raise UnauthorizedError("User not found")
    if user.status != UserStatus.ACTIVE:
        raise ForbiddenError("Account is suspended")
    return user


def require_roles(*roles: UserRole) -> Callable[..., User]:
    async def _guard(user: User = Depends(get_current_user)) -> User:
        if roles and user.role not in roles:
            raise ForbiddenError("Insufficient permissions for this action")
        return user

    return _guard  # type: ignore[return-value]


CONTENT_ROLES = (UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.CONTENT_EDITOR)
BOOKING_ROLES = (UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.BOOKING_AGENT)
ADMIN_ROLES = (UserRole.SUPER_ADMIN, UserRole.ADMIN)


async def _send_revalidation(tags: list[str]) -> None:
    url = settings.WEB_REVALIDATE_URL.strip()
    if not url:
        return
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.post(
                url,
                json={"tags": tags},
                headers={"x-revalidate-secret": settings.REVALIDATE_SECRET},
            )
            if res.status_code >= 400:
                logger.warning("Revalidation webhook returned %s: %s", res.status_code, res.text[:200])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Revalidation webhook failed: %s", exc)


def trigger_revalidation(tags: list[str] | None = None) -> None:
    """Fire-and-forget ISR revalidation so landing page reflects admin edits immediately."""
    if not settings.WEB_REVALIDATE_URL.strip():
        return
    asyncio.create_task(_send_revalidation(tags or ["content"]))
