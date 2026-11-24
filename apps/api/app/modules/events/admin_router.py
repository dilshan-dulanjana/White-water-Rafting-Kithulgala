"""Admin events router – CRUD for promotions and seasonal events."""
from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, status
from pydantic import BaseModel, Field
from slugify import slugify

from app.core.deps import CONTENT_ROLES, require_roles, trigger_revalidation
from app.core.errors import ConflictError, NotFoundError
from app.modules.events.models import DiscountType, Event, EventStatus
from app.modules.events.router import serialize_event
from app.modules.users.models import User

router = APIRouter(prefix="/events", tags=["admin-events"])


class EventIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    slug: str | None = None
    banner: str = ""
    description: str = ""
    start_date: date
    end_date: date
    discount_type: DiscountType = DiscountType.PERCENT
    discount_value: float = Field(default=0.0, ge=0)
    promo_code: str = ""
    package_ids: list[str] = Field(default_factory=list)
    show_on_home: bool = True
    status: EventStatus = EventStatus.ACTIVE


class EventPatch(BaseModel):
    title: str | None = None
    slug: str | None = None
    banner: str | None = None
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    discount_type: DiscountType | None = None
    discount_value: float | None = None
    promo_code: str | None = None
    package_ids: list[str] | None = None
    show_on_home: bool | None = None
    status: EventStatus | None = None


@router.get("")
async def admin_list_events(
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    events = await Event.find_all().sort("-start_date").to_list()
    return [serialize_event(e) for e in events]


@router.post("", status_code=status.HTTP_201_CREATED)
async def admin_create_event(
    payload: EventIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    slug = slugify(payload.slug or payload.title)
    if await Event.find_one(Event.slug == slug):
        raise ConflictError(f"Event with slug '{slug}' already exists")
    data = payload.model_dump()
    data["slug"] = slug
    event = Event(**data)
    await event.insert()
    trigger_revalidation(["content"])
    return serialize_event(event)


@router.patch("/{event_id}")
async def admin_update_event(
    event_id: str, payload: EventPatch, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(event_id):
        raise NotFoundError("Event not found")
    event = await Event.get(PydanticObjectId(event_id))
    if event is None:
        raise NotFoundError("Event not found")
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        new_slug = slugify(data["slug"])
        existing = await Event.find_one(Event.slug == new_slug)
        if existing and str(existing.id) != event_id:
            raise ConflictError(f"Event with slug '{new_slug}' already exists")
        data["slug"] = new_slug
    for k, v in data.items():
        setattr(event, k, v)
    event.updated_at = datetime.now(UTC)
    await event.save()
    trigger_revalidation(["content"])
    return serialize_event(event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_event(
    event_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(event_id):
        raise NotFoundError("Event not found")
    event = await Event.get(PydanticObjectId(event_id))
    if event is None:
        raise NotFoundError("Event not found")
    await event.delete()
    trigger_revalidation(["content"])
