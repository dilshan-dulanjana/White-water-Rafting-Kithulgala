"""MongoDB connection and Beanie registration."""

from __future__ import annotations

import logging
from typing import Any

from beanie import Document, init_beanie
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.modules.activities.models import Activity
from app.modules.audit.models import AuditLog
from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import Booking, SlotReservation
from app.modules.content.models import Faq, PageSection, Post, Review
from app.modules.customers.models import Customer, PasswordReset
from app.modules.events.models import Event
from app.modules.media.models import Media, Video
from app.modules.packages.models import Package
from app.modules.settings.models import SiteSettings
from app.modules.users.models import Session, User

logger = logging.getLogger(__name__)

DOCUMENT_MODELS: list[type[Document]] = [
    User,
    Session,
    Customer,
    PasswordReset,
    Package,
    Activity,
    BlockedSlot,
    Booking,
    SlotReservation,
    Event,
    Media,
    Video,
    PageSection,
    Post,
    Faq,
    Review,
    SiteSettings,
    AuditLog,
]

_client: AsyncMongoClient[dict[str, Any]] | None = None


async def _migrate(db: AsyncDatabase[dict[str, Any]]) -> None:
    """Drops indexes of earlier versions that clash with today's; Beanie then builds the new ones.
    Only indexes are touched, never documents. Safe to run at every start."""
    existing = await db.list_collection_names()
    if "sessions" in existing:
        old = (await db.sessions.index_information()).get("expires_at_1")
        if old and "expireAfterSeconds" not in old:
            await db.sessions.drop_index("expires_at_1")  # now removes expired sessions by itself
    if "blocked_slots" in existing and "date_1_slot_1" in await db.blocked_slots.index_information():
        await db.blocked_slots.drop_index("date_1_slot_1")  # now called date_slot


async def connect(*, migrate: bool = True) -> None:
    """tz_aware: dates come back as UTC-aware, so they compare safely with utcnow()."""
    global _client
    _client = AsyncMongoClient(settings.MONGODB_URI, tz_aware=True, serverSelectionTimeoutMS=5000)
    db = _client[settings.MONGODB_DB_NAME]
    if migrate:
        await _migrate(db)
    await init_beanie(database=db, document_models=DOCUMENT_MODELS, skip_indexes=not migrate)
    logger.info("Connected to MongoDB")


async def disconnect() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None


async def ping() -> bool:
    if _client is None:
        return False
    try:
        await _client.admin.command("ping")
    except Exception:
        logger.exception("MongoDB ping failed")
        return False
    return True
