"""Public site settings router – returns contact, social, and SEO defaults."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.modules.settings.models import SiteSettings

router = APIRouter(prefix="/settings", tags=["settings"])


async def get_or_create_settings() -> SiteSettings:
    doc = await SiteSettings.find_one()
    if doc is None:
        doc = SiteSettings(
            whatsapp_number="+94771234567",
            phone_number="+94 77 123 4567",
            email="info@kithulgalarafting.com",
            address="Kithulgala, Sabaragamuwa Province, Sri Lanka",
            google_maps_url="https://maps.google.com/?q=Kithulgala,Sri+Lanka",
            seo_title="Kithulgala Rafting – Sri Lanka's #1 White Water Adventure",
            seo_description="Experience world-class white water rafting on the Kelani River in Kithulgala, Sri Lanka.",
            seo_keywords="rafting,kithulgala,sri lanka,white water,adventure,kelani river",
            default_currency="LKR",
            fx_rates={"USD": 300, "EUR": 330},
            facebook_url="https://facebook.com",
            instagram_url="https://instagram.com",
            youtube_channel_url="https://youtube.com",
        )
        await doc.insert()
    return doc


@router.get("")
async def get_public_settings() -> dict[str, Any]:
    s = await get_or_create_settings()
    return {
        "whatsapp_number": s.whatsapp_number,
        "phone_number": s.phone_number,
        "email": s.email,
        "address": s.address,
        "google_maps_url": s.google_maps_url,
        "facebook_url": s.facebook_url,
        "instagram_url": s.instagram_url,
        "youtube_channel_url": s.youtube_channel_url,
        "tripadvisor_url": s.tripadvisor_url,
        "seo_title": s.seo_title,
        "seo_description": s.seo_description,
        "seo_keywords": s.seo_keywords,
        "default_currency": s.default_currency,
        "fx_rates": s.fx_rates,
    }
