"""SiteSettings singleton Beanie Document model."""
from __future__ import annotations

from datetime import UTC, datetime

from beanie import Document
from pydantic import Field


class SiteSettings(Document):
    """
    Singleton collection – there should only be one document.
    Staff edit this via the admin dashboard.
    """
    # Contact info
    whatsapp_number: str = ""
    phone_number: str = ""
    email: str = ""
    address: str = ""
    google_maps_url: str = ""

    # SEO overrides
    seo_title: str = ""
    seo_description: str = ""
    seo_keywords: str = ""

    # Business settings
    auto_approve_after_verify: bool = False
    slot_hold_minutes: int = 15
    otp_expiry_minutes: int = 10
    max_otp_attempts: int = 5
    max_otp_resends: int = 3
    otp_resend_cooldown_seconds: int = 60

    # Currency
    default_currency: str = "LKR"
    fx_rates: dict = Field(default_factory=dict)  # {USD: 320, EUR: 350, ...}

    # Social links
    facebook_url: str = ""
    instagram_url: str = ""
    youtube_channel_url: str = ""
    tripadvisor_url: str = ""

    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "settings"

