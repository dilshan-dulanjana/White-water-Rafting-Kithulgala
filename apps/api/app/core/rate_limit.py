"""
Redis-backed rate limiting using the `limits` library.
Usage:
    from app.core.rate_limit import RateLimiter, rate_limit_dependency
"""
from __future__ import annotations

import logging
from typing import Callable

from fastapi import Depends, Request

from app.core.errors import RateLimitError

logger = logging.getLogger(__name__)

# We store the redis connection lazily so tests can monkeypatch.
_storage: object | None = None


def _get_storage() -> object:
    global _storage
    if _storage is None:
        from limits.storage import RedisStorage  # type: ignore[import-untyped]

        from app.core.config import settings

        _storage = RedisStorage(settings.REDIS_URL)
    return _storage


def rate_limit(
    limit: str,
    key_func: Callable[[Request], str] | None = None,
) -> Callable[[Request], None]:
    """
    Return a FastAPI dependency that enforces the given rate limit.

    Args:
        limit: e.g. "5 per minute", "100 per hour"
        key_func: extracts the rate-limit key from the request (defaults to client IP)
    """
    from limits import parse  # type: ignore[import-untyped]
    from limits.strategies import FixedWindowRateLimiter  # type: ignore[import-untyped]

    parsed = parse(limit)
    limiter = FixedWindowRateLimiter(_get_storage())

    def _default_key(request: Request) -> str:
        return request.client.host if request.client else "unknown"  # type: ignore[union-attr]

    _key_fn = key_func or _default_key

    async def dependency(request: Request) -> None:
        key = _key_fn(request)
        if not limiter.hit(parsed, key):
            raise RateLimitError()

    return dependency

