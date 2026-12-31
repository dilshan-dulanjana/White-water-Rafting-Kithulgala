"""Activity management."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.content_types import ImageIn
from app.core.crud import apply_changes, patch_data, published, unique_slug
from app.core.deps import CONTENT_ROLES, get_or_404, require_roles
from app.modules.activities.models import Activity
from app.modules.activities.router import serialize_activity
from app.modules.packages.models import DifficultyLevel
from app.modules.users.models import User

router = APIRouter(prefix="/activities", tags=["admin-activities"])
editor = require_roles(*CONTENT_ROLES)


class ActivityIn(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    slug: str | None = Field(default=None, max_length=140)
    description: str = Field(default="", max_length=3000)
    images: list[ImageIn] = Field(default_factory=list, max_length=20)
    duration_minutes: int = Field(default=90, ge=15, le=1440)
    difficulty: DifficultyLevel = DifficultyLevel.MODERATE
    price_local: int = Field(gt=0)
    price_foreign: int = Field(gt=0)
    is_active: bool = True
    order: int = 0


class ActivityPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    slug: str | None = Field(default=None, max_length=140)
    description: str | None = Field(default=None, max_length=3000)
    images: list[ImageIn] | None = Field(default=None, max_length=20)
    duration_minutes: int | None = Field(default=None, ge=15, le=1440)
    difficulty: DifficultyLevel | None = None
    price_local: int | None = Field(default=None, gt=0)
    price_foreign: int | None = Field(default=None, gt=0)
    is_active: bool | None = None
    order: int | None = None


@router.get("")
async def list_activities(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [serialize_activity(a) for a in await Activity.find_all().sort("+order", "-created_at").to_list()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_activity(payload: ActivityIn, user: User = Depends(editor)) -> dict[str, Any]:
    slug = await unique_slug(Activity, payload.slug or payload.name)
    item = Activity(**{**payload.model_dump(), "slug": slug})
    await item.insert()
    await published("CREATE_ACTIVITY", "activity", item.id, user)
    return serialize_activity(item)


@router.patch("/{activity_id}")
async def update_activity(activity_id: str, payload: ActivityPatch, user: User = Depends(editor)) -> dict[str, Any]:
    item = await get_or_404(Activity, activity_id, "Activity")
    changes = patch_data(payload)
    if changes.get("slug"):
        changes["slug"] = await unique_slug(Activity, changes["slug"], item.id)
    else:
        changes.pop("slug", None)
    await apply_changes(item, changes)
    await published("UPDATE_ACTIVITY", "activity", item.id, user)
    return serialize_activity(item)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_activity(activity_id: str, user: User = Depends(editor)) -> None:
    item = await get_or_404(Activity, activity_id, "Activity")
    await item.delete()
    await published("DELETE_ACTIVITY", "activity", activity_id, user)
