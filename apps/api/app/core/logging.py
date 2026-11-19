"""
Centralised, structured JSON logging.
In development we use a human-readable format; in production we emit JSON
so log-aggregation tools (Loki, CloudWatch, Datadog) can parse fields.
"""
from __future__ import annotations

import logging
import sys

from app.core.config import settings

_CONFIGURED = False


def configure_logging() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    level = logging.DEBUG if settings.ENVIRONMENT == "development" else logging.INFO

    if settings.ENVIRONMENT == "production":
        # Minimal JSON format – plug in python-json-logger if you want full JSON.
        fmt = '{"ts":"%(asctime)s","lvl":"%(levelname)s","mod":"%(name)s","msg":"%(message)s"}'
    else:
        fmt = "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s"

    logging.basicConfig(
        level=level,
        format=fmt,
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    # Quiet noisy libraries in production
    for noisy in ("pymongo", "motor", "beanie", "celery"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

