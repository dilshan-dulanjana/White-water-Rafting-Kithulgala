"""Celery application. Redis is the broker; results are not stored."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery("kithulgala", broker=settings.REDIS_URL, include=["app.worker.tasks"])
celery_app.conf.update(
    task_ignore_result=True,
    task_acks_late=True,  # a task interrupted by a deploy is run again
    task_time_limit=120,
    timezone=settings.BUSINESS_TIMEZONE,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout": 3, "socket_timeout": 5},
    worker_hijack_root_logger=False,
    beat_schedule={
        "expire-overdue-requests": {"task": "expire_overdue_bookings", "schedule": crontab(minute=5)},
        "remind-tomorrow": {"task": "send_reminders", "schedule": crontab(hour=17, minute=0)},
    },
)
