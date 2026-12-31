"""Redis-backed rate limiting. Each limiter has its own namespace, so login attempts never
eat into the booking allowance."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from functools import lru_cache

from fastapi import Request
from limits import parse
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.errors import RateLimitError

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _limiter() -> MovingWindowRateLimiter:
    return MovingWindowRateLimiter(storage_from_string(settings.RATE_LIMIT_STORAGE_URI or settings.REDIS_URL))


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def enforce(namespace: str, limit: str, key: str) -> None:
    try:
        allowed = await run_in_threadpool(_limiter().hit, parse(limit), namespace, key)
    except Exception:  # Redis down: stay open. Account lockout lives in MongoDB and still applies.
        logger.exception("Rate limiter unavailable")
        return
    if not allowed:
        raise RateLimitError()


def rate_limit(namespace: str, limit: str) -> Callable[[Request], Awaitable[None]]:
    async def dependency(request: Request) -> None:
        await enforce(namespace, limit, client_ip(request))

    return dependency
