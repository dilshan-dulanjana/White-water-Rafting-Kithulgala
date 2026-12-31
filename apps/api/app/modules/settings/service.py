from __future__ import annotations

from app.modules.settings.models import SiteSettings


async def get_site_settings() -> SiteSettings:
    """The singleton is created at start-up (scripts/seed.py); an unsaved default is a safe fallback."""
    return await SiteSettings.find_one() or SiteSettings()
