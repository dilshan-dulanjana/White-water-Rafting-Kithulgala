"""Trips happen in Sri Lanka, servers run in UTC. All "today" logic goes through here."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from app.core.config import settings

BUSINESS_TZ = ZoneInfo(settings.BUSINESS_TIMEZONE)


def utcnow() -> datetime:
    return datetime.now(UTC)


def local_today() -> date:
    return datetime.now(BUSINESS_TZ).date()


def trip_start(day: date, slot: str) -> datetime:
    """Timezone-aware start of a trip; slot is validated 'HH:MM'."""
    hours, minutes = slot.split(":")
    return datetime.combine(day, time(int(hours), int(minutes)), tzinfo=BUSINESS_TZ)
