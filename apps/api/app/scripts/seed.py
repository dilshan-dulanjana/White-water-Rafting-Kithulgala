"""Load starter content once. Safe to run on every deploy.

It never overwrites or re-adds anything: each collection is filled only if empty, and only the
first time. Prices are placeholders for the Admin to correct.

    python -m app.scripts.seed
"""

from __future__ import annotations

import asyncio

from beanie import Document

from app.db.init import connect, disconnect
from app.modules.activities.models import Activity
from app.modules.content.models import Faq
from app.modules.media.models import Media
from app.modules.packages.models import DifficultyLevel, Package, PackageStatus
from app.modules.settings.models import SiteSettings

SEED_VERSION = 1


def _image(name: str, alt: str) -> list[dict[str, str]]:
    return [{"url": f"/prototype/{name}.webp", "alt": alt}]


def _prices(local: int, local_child: int, foreign: int, foreign_child: int) -> list[dict[str, object]]:
    return [
        {"audience": "LOCAL", "age_group": "ADULT", "currency": "LKR", "amount": local * 100},
        {"audience": "LOCAL", "age_group": "CHILD", "currency": "LKR", "amount": local_child * 100},
        {"audience": "FOREIGN", "age_group": "ADULT", "currency": "USD", "amount": foreign * 100},
        {"audience": "FOREIGN", "age_group": "CHILD", "currency": "USD", "amount": foreign_child * 100},
    ]


def _activities() -> list[Document]:
    return [
        Activity(
            name="White Water Rafting",
            slug="white-water-rafting",
            order=0,
            duration_minutes=120,
            description="Paddle the Kelani River rapids with a guide in every raft.",
            images=_image("classic-rafting", "A raft crew paddling through white water"),
            difficulty="MODERATE",
            price_local=450000,
            price_foreign=3500,
        ),
        Activity(
            name="Waterfall Canyoning",
            slug="waterfall-canyoning",
            order=1,
            duration_minutes=90,
            description="Climb, slide and swim down a rainforest stream to its waterfall pools.",
            difficulty="HARD",
            price_local=350000,
            price_foreign=2800,
        ),
        Activity(
            name="Confidence Jumps and Stream Slides",
            slug="confidence-jump",
            order=2,
            duration_minutes=60,
            description="Natural rock slides and jumps into deep pools, at your own pace.",
            difficulty="EASY",
            price_local=250000,
            price_foreign=2000,
        ),
    ]


_GEAR = ["Life jacket, helmet and paddle", "Guide in every raft", "Safety briefing", "Changing rooms"]


def _packages() -> list[Document]:
    return [
        Package(
            title="Classic Rafting",
            slug="classic-rafting",
            order=0,
            status=PackageStatus.PUBLISHED,
            summary="The main Kelani River run. A good first trip.",
            duration_minutes=120,
            difficulty=DifficultyLevel.MODERATE,
            min_age=12,
            pricing=_prices(4500, 3500, 35, 25),
            inclusions=_GEAR,
            itinerary=[
                "Arrive and change",
                "Safety briefing and paddle practice",
                "Raft the river",
                "Shower and dry off",
            ],
            images=_image("classic-rafting", "A raft crew paddling through white water"),
        ),
        Package(
            title="Family River Trip",
            slug="family-river-trip",
            order=1,
            status=PackageStatus.PUBLISHED,
            summary="An easier stretch at a slower pace, with time to swim.",
            duration_minutes=90,
            difficulty=DifficultyLevel.EASY,
            min_age=8,
            pricing=_prices(4000, 3000, 30, 20),
            inclusions=_GEAR,
            itinerary=["Arrive and change", "Safety briefing", "Gentle rapids and a swim stop"],
            images=_image("family-adventure", "A family in life jackets on a calm part of the river"),
        ),
        Package(
            title="Adventure Day",
            slug="adventure-day",
            order=2,
            status=PackageStatus.PUBLISHED,
            summary="Rafting, canyoning and confidence jumps in one day.",
            duration_minutes=360,
            difficulty=DifficultyLevel.HARD,
            min_age=14,
            pricing=_prices(9500, 8000, 70, 55),
            inclusions=[*_GEAR, "Lunch"],
            itinerary=["Canyoning and rock slides", "Lunch", "Raft the river"],
            images=_image("extreme-rapids", "A raft dropping into a large rapid"),
        ),
    ]


def _faqs() -> list[Document]:
    pairs = [
        ("Do I need experience?", "No. Your guide teaches the paddle strokes and safety signals before you start."),
        (
            "Do I need to swim?",
            "Everyone wears a life jacket. If you cannot swim, tell us when you book so we "
            "can advise you on the right trip.",
        ),
        ("How do I pay?", "You pay at the center on the day, in cash or by card. Booking online is free."),
        (
            "When is my booking confirmed?",
            "After you send a request we call or WhatsApp you. You then get a "
            "confirmation email, and your account shows the trip as confirmed.",
        ),
        (
            "What if it rains?",
            "Rafting runs in normal rain. If the river is unsafe we move your trip to another "
            "time or cancel it at no cost.",
        ),
    ]
    return [Faq(question=q, answer=a, order=i) for i, (q, a) in enumerate(pairs)]


def _gallery() -> list[Document]:
    photos = [
        ("gallery-river-bend", "A raft on a bend of the Kelani River below forested hills"),
        ("extreme-rapids", "A raft dropping into a large rapid"),
        ("gallery-riverside-briefing", "A guide giving the safety briefing beside the river"),
        ("family-adventure", "A family in life jackets on a calm part of the river"),
    ]
    return [
        Media(url=f"/prototype/{name}.webp", alt=alt, folder="gallery", order=i) for i, (name, alt) in enumerate(photos)
    ]


async def seed() -> list[str]:
    """Returns the names of the collections that were filled."""
    site = await SiteSettings.find_one()
    if site is None:
        site = SiteSettings(
            address="Kithulgala, Sri Lanka",
            seo_title="White Water Rafting in Kithulgala, Sri Lanka",
            seo_description="Book guided white water rafting and adventure activities on the Kelani River in "
            "Kithulgala, Sri Lanka. Choose a time online and pay when you arrive.",
        )
        await site.insert()
    if site.seed_version >= SEED_VERSION:
        return []
    filled = []
    for model, build in ((Activity, _activities), (Package, _packages), (Faq, _faqs), (Media, _gallery)):
        if await model.count() == 0:
            for doc in build():
                await doc.insert()
            filled.append(model.__name__)
    await site.set({SiteSettings.seed_version: SEED_VERSION})
    return filled


async def _run() -> None:
    await connect()
    try:
        filled = await seed()
        print(f"Seeded: {', '.join(filled)}" if filled else "Nothing to seed")
    finally:
        await disconnect()


if __name__ == "__main__":
    asyncio.run(_run())
