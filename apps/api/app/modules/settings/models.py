"""Site settings singleton, edited from the admin app."""

from __future__ import annotations

from datetime import UTC, datetime

from beanie import Document
from pydantic import Field


class SiteSettings(Document):
    # Contact
    whatsapp_number: str = ""
    phone_number: str = ""
    email: str = ""
    address: str = ""
    google_maps_url: str = ""
    # SEO
    seo_title: str = ""
    seo_description: str = ""
    seo_keywords: str = ""
    # Booking rules
    time_slots: list[str] = Field(default_factory=lambda: ["08:00", "11:00", "14:00", "16:00"])
    groups_per_slot: int = 1  # confirmed bookings that fit in one departure
    min_notice_hours: int = 2
    cancellation_hours: int = 48
    fx_rates: dict[str, float] = Field(default_factory=lambda: {"USD": 300.0})
    # Social
    facebook_url: str = ""
    instagram_url: str = ""
    youtube_channel_url: str = ""
    tripadvisor_url: str = ""

    seed_version: int = 0  # set once starter content has been loaded
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "settings"
