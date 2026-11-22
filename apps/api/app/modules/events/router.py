"""Public events & promotions router."""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter

from app.modules.events.models import Event, EventStatus

router = APIRouter(prefix="/events", tags=["events"])


def serialize_event(e: Event) -> dict[str, Any]:
    return {
        "id": str(e.id),
        "title": e.title,
        "slug": e.slug,
        "banner": e.banner,
        "description": e.description,
        "start_date": e.start_date.isoformat(),
        "end_date": e.end_date.isoformat(),
        "discount_type": e.discount_type.value,
        "discount_value": e.discount_value,
        "promo_code": e.promo_code,
        "package_ids": e.package_ids,
        "show_on_home": e.show_on_home,
        "status": e.status.value,
    }


@router.get("")
async def list_events() -> list[dict[str, Any]]:
    today = date.today()
    events = (
        await Event.find(
            Event.status == EventStatus.ACTIVE,
            Event.show_on_home == True,  # noqa: E712
            Event.end_date >= today,
        )
        .sort("+start_date")
        .to_list()
    )
    return [serialize_event(e) for e in events]
