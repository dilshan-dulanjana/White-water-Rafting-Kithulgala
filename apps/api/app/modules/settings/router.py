"""Public site settings: contact, social, SEO and the booking rules customers need to see."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.modules.settings.models import SiteSettings
from app.modules.settings.service import get_site_settings

router = APIRouter(prefix="/settings", tags=["settings"])


def serialize_settings(s: SiteSettings) -> dict[str, Any]:
    return s.model_dump(mode="json", exclude={"id", "revision_id", "seed_version"})


@router.get("")
async def public_settings() -> dict[str, Any]:
    return serialize_settings(await get_site_settings())
