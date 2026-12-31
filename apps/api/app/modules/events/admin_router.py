"""Event and promotion management."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, StringConstraints

from app.core.crud import apply_changes, patch_data, published, unique_slug
from app.core.deps import CONTENT_ROLES, get_or_404, require_roles
from app.core.errors import ConflictError, UnprocessableError
from app.core.validators import SafeUrl
from app.modules.bookings.schemas import ObjectIdStr
from app.modules.events.models import DiscountType, Event, EventStatus
from app.modules.events.router import serialize_event
from app.modules.users.models import User

router = APIRouter(prefix="/events", tags=["admin-events"])
editor = require_roles(*CONTENT_ROLES)

PromoCode = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^([A-Za-z0-9_-]{3,30})?$")]


class EventIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    slug: str | None = Field(default=None, max_length=160)
    banner: SafeUrl = ""
    description: str = Field(default="", max_length=3000)
    start_date: dt.date
    end_date: dt.date
    discount_type: DiscountType = DiscountType.PERCENT
    discount_value: float = Field(default=0.0, ge=0)
    promo_code: PromoCode = ""
    package_ids: list[ObjectIdStr] = Field(default_factory=list, max_length=100)
    show_on_home: bool = True
    status: EventStatus = EventStatus.ACTIVE


class EventPatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    slug: str | None = Field(default=None, max_length=160)
    banner: SafeUrl | None = None
    description: str | None = Field(default=None, max_length=3000)
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    discount_type: DiscountType | None = None
    discount_value: float | None = Field(default=None, ge=0)
    promo_code: PromoCode | None = None
    package_ids: list[ObjectIdStr] | None = Field(default=None, max_length=100)
    show_on_home: bool | None = None
    status: EventStatus | None = None


async def _check(event: Event) -> None:
    """Rules across fields, checked on the final state so a partial edit cannot break them."""
    if event.end_date < event.start_date:
        raise UnprocessableError("The last trip date must be on or after the first")
    if event.discount_type == DiscountType.PERCENT and event.discount_value > 100:
        raise UnprocessableError("A percentage discount cannot be over 100")
    if event.promo_code and not event.discount_value:
        raise UnprocessableError("Enter a discount for this promo code")
    if event.promo_code and event.status == EventStatus.ACTIVE:
        clash = await Event.find_one(
            Event.promo_code == event.promo_code, Event.status == EventStatus.ACTIVE, Event.id != event.id
        )
        if clash:
            raise ConflictError(f"The code {event.promo_code} is already used by '{clash.title}'")


@router.get("")
async def list_events(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [serialize_event(e) for e in await Event.find_all().sort("-start_date").to_list()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_event(payload: EventIn, user: User = Depends(editor)) -> dict[str, Any]:
    slug = await unique_slug(Event, payload.slug or payload.title)
    event = Event(**{**payload.model_dump(), "slug": slug})
    await _check(event)
    await event.insert()
    await published("CREATE_EVENT", "event", event.id, user)
    return serialize_event(event)


@router.patch("/{event_id}")
async def update_event(event_id: str, payload: EventPatch, user: User = Depends(editor)) -> dict[str, Any]:
    event = await get_or_404(Event, event_id, "Event")
    changes = patch_data(payload)
    if changes.get("slug"):
        changes["slug"] = await unique_slug(Event, changes["slug"], event.id)
    else:
        changes.pop("slug", None)
    await _check(event.model_copy(update=changes))
    await apply_changes(event, changes)
    await published("UPDATE_EVENT", "event", event.id, user)
    return serialize_event(event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(event_id: str, user: User = Depends(editor)) -> None:
    event = await get_or_404(Event, event_id, "Event")
    await event.delete()
    await published("DELETE_EVENT", "event", event_id, user)
