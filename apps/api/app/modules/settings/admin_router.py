"""Site settings editing (Admin and Super Admin)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.deps import ADMIN_ROLES, require_roles, trigger_revalidation
from app.core.time import utcnow
from app.core.validators import SafeUrl, SlotTime
from app.modules.audit.service import log_action
from app.modules.settings.router import serialize_settings
from app.modules.settings.service import get_site_settings
from app.modules.users.models import User

router = APIRouter(prefix="/settings", tags=["admin-settings"])


class SettingsUpdateIn(BaseModel):
    whatsapp_number: str | None = Field(default=None, max_length=30)
    phone_number: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=300)
    google_maps_url: SafeUrl | None = None
    facebook_url: SafeUrl | None = None
    instagram_url: SafeUrl | None = None
    youtube_channel_url: SafeUrl | None = None
    tripadvisor_url: SafeUrl | None = None
    seo_title: str | None = Field(default=None, max_length=120)
    seo_description: str | None = Field(default=None, max_length=320)
    seo_keywords: str | None = Field(default=None, max_length=400)
    time_slots: list[SlotTime] | None = Field(default=None, min_length=1, max_length=12)
    groups_per_slot: int | None = Field(default=None, ge=1, le=50)
    min_notice_hours: int | None = Field(default=None, ge=0, le=168)
    cancellation_hours: int | None = Field(default=None, ge=0, le=336)
    fx_rates: dict[str, Annotated[float, Field(gt=0)]] | None = None

    @field_validator("time_slots")
    @classmethod
    def _sorted_unique(cls, v: list[str] | None) -> list[str] | None:
        return sorted(set(v)) if v else v


@router.get("")
async def admin_get_settings(user: User = Depends(require_roles(*ADMIN_ROLES))) -> dict[str, Any]:
    return serialize_settings(await get_site_settings())


@router.put("")
async def admin_update_settings(
    payload: SettingsUpdateIn, user: User = Depends(require_roles(*ADMIN_ROLES))
) -> dict[str, Any]:
    s = await get_site_settings()
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(s, field, value)
    s.updated_at = utcnow()
    await s.save()
    await log_action(
        "UPDATE_SETTINGS", "settings", str(s.id), str(user.id), "admin", metadata={"fields": sorted(changes)}
    )
    trigger_revalidation()
    return serialize_settings(s)
