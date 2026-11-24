"""
Beanie (async MongoDB ODM) initialisation.
All Document subclasses must be imported here so Beanie can register them.
"""
from __future__ import annotations

import logging

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings

# ── Import every Beanie Document model ───────────────────────────────────────
from app.modules.users.models import User, Session
from app.modules.packages.models import Package, Category, SlotInventory
from app.modules.activities.models import Activity
from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import Booking, EmailVerification
from app.modules.customers.models import Customer, Consent
from app.modules.events.models import Event, PromoCode
from app.modules.media.models import Media
from app.modules.videos.models import Video
from app.modules.content.models import PageSection, Post, Faq, Review
from app.modules.settings.models import SiteSettings
from app.modules.audit.models import AuditLog
from app.modules.notifier.models import Message
# Phase 2 – create model only, no routes
from app.modules.payments.models import Payment

logger = logging.getLogger(__name__)

_client: AsyncIOMotorClient | None = None  # type: ignore[type-arg]


async def init_beanie_db() -> None:
    global _client
    logger.info("Connecting to MongoDB database: %s", settings.MONGODB_DB_NAME)
    _client = AsyncIOMotorClient(settings.MONGODB_URI)

    await init_beanie(
        database=_client[settings.MONGODB_DB_NAME],
        document_models=[
            User,
            Session,
            Package,
            Category,
            SlotInventory,
            Activity,
            BlockedSlot,
            Booking,
            EmailVerification,
            Customer,
            Consent,
            Event,
            PromoCode,
            Media,
            Video,
            PageSection,
            Post,
            Faq,
            Review,
            SiteSettings,
            AuditLog,
            Message,
            Payment,
        ],
    )
    logger.info("Beanie initialised successfully.")

