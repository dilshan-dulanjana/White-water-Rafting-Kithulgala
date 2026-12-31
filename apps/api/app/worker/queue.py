from __future__ import annotations

import functools
import logging
from typing import Any

from starlette.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)


async def enqueue(task: Any, *args: Any) -> None:
    """Queue a background task. A broker outage is logged but never fails the customer's
    request: the booking is already saved and visible in the admin app."""
    try:
        await run_in_threadpool(functools.partial(task.apply_async, args=args, retry=False))
    except Exception:
        logger.exception("Could not queue %s", task.name)
