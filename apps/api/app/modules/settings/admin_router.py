"""Admin site settings router – singleton get/update."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.deps import ADMIN_ROLES, require_roles, trigger_revalidation
from app.modules.audit.service import log_action
from app.modules.settings.router import get_or_create_settings
from app.modules.users.models import User

router = APIRouter(prefix="/settings", tags=["admin-settings"])


class SettingsUpdateIn(BaseModel):
    whatsapp_number: str | None = None
    phone_number: str | None = None
    email: str | None = None
    address: str | None = None
    google_maps_url: str | None = None
    facebook_url: str | None = None
    instagram_url: str | None = None
    youtube_channel_url: str | None = None
    tripadvisor_url: str | None = None
    seo_title: str | None = None
    seo_description: str | None = None
    seo_keywords: str | None = None
    default_currency: str | None = None
    fx_rates: dict[str, float] | None = None
    auto_approve_after_verify: bool | None = None


def _serialize_admin_settings(s: Any) -> dict[str, Any]:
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
        "auto_approve_after_verify": s.auto_approve_after_verify,
        "updated_at": s.updated_at.isoformat(),
    }


@router.get("")
async def admin_get_settings(user: User = Depends(require_roles(*ADMIN_ROLES))) -> dict[str, Any]:
    s = await get_or_create_settings()
    return _serialize_admin_settings(s)


@router.put("")
async def admin_update_settings(
    payload: SettingsUpdateIn,
    user: User = Depends(require_roles(*ADMIN_ROLES)),
) -> dict[str, Any]:
    s = await get_or_create_settings()
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    s.updated_at = datetime.now(UTC)
    await s.save()
    await log_action("UPDATE_SETTINGS", "settings", str(s.id), str(user.id), "admin")
    trigger_revalidation(["content"])
    return _serialize_admin_settings(s)
