"""Admin activities router – CRUD for selectable adventure activities."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, status
from pydantic import BaseModel, Field
from slugify import slugify

from app.core.deps import CONTENT_ROLES, require_roles, trigger_revalidation
from app.core.errors import ConflictError, NotFoundError
from app.modules.activities.models import Activity
from app.modules.activities.router import serialize_activity
from app.modules.audit.service import log_action
from app.modules.users.models import User

router = APIRouter(prefix="/activities", tags=["admin-activities"])


class ActivityIn(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    slug: str | None = None
    description: str = ""
    images: list[dict[str, Any]] = Field(default_factory=list)
    duration_minutes: int = Field(default=90, ge=15, le=1440)
    difficulty: str = "MODERATE"
    price_local: int = Field(default=450000, ge=0)
    price_foreign: int = Field(default=3500, ge=0)
    is_active: bool = True
    order: int = 0


class ActivityPatch(BaseModel):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    images: list[dict[str, Any]] | None = None
    duration_minutes: int | None = None
    difficulty: str | None = None
    price_local: int | None = None
    price_foreign: int | None = None
    is_active: bool | None = None
    order: int | None = None


@router.get("")
async def admin_list_activities(
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    items = await Activity.find_all().sort("+order", "-created_at").to_list()
    return [serialize_activity(a) for a in items]


@router.post("", status_code=status.HTTP_201_CREATED)
async def admin_create_activity(
    payload: ActivityIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    slug = slugify(payload.slug or payload.name)
    if await Activity.find_one(Activity.slug == slug):
        raise ConflictError(f"Activity with slug '{slug}' already exists")
    data = payload.model_dump()
    data["slug"] = slug
    item = Activity(**data)
    await item.insert()
    await log_action("CREATE_ACTIVITY", "activity", str(item.id), str(user.id), "admin")
    trigger_revalidation(["content"])
    return serialize_activity(item)


@router.patch("/{activity_id}")
async def admin_update_activity(
    activity_id: str,
    payload: ActivityPatch,
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(activity_id):
        raise NotFoundError("Activity not found")
    item = await Activity.get(PydanticObjectId(activity_id))
    if item is None:
        raise NotFoundError("Activity not found")
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        new_slug = slugify(data["slug"])
        existing = await Activity.find_one(Activity.slug == new_slug)
        if existing and str(existing.id) != activity_id:
            raise ConflictError(f"Activity with slug '{new_slug}' already exists")
        data["slug"] = new_slug
    for k, v in data.items():
        setattr(item, k, v)
    item.updated_at = datetime.now(UTC)
    await item.save()
    await log_action("UPDATE_ACTIVITY", "activity", str(item.id), str(user.id), "admin")
    trigger_revalidation(["content"])
    return serialize_activity(item)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_activity(
    activity_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(activity_id):
        raise NotFoundError("Activity not found")
    item = await Activity.get(PydanticObjectId(activity_id))
    if item is None:
        raise NotFoundError("Activity not found")
    await item.delete()
    await log_action("DELETE_ACTIVITY", "activity", activity_id, str(user.id), "admin")
    trigger_revalidation(["content"])
