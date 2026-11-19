"""
Celery application – connects to Redis broker and result backend.
"""
from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "kithulgala",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Colombo",
    enable_utc=True,
    # Beat schedule – runs in the celery worker with --beat flag
    beat_schedule={
        "expire-stale-bookings-every-minute": {
            "task": "app.worker.tasks.expire_stale_bookings",
            "schedule": 60.0,  # every 60 seconds
        },
    },
)

