"""Current and upcoming events and promotions."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.time import local_today
from app.modules.events.models import Event, EventStatus

router = APIRouter(prefix="/events", tags=["events"])


def serialize_event(e: Event) -> dict[str, Any]:
    return {**e.model_dump(mode="json", exclude={"id", "revision_id"}), "id": str(e.id)}


@router.get("")
async def list_events() -> list[dict[str, Any]]:
    events = (
        await Event.find(
            Event.status == EventStatus.ACTIVE,
            Event.show_on_home == True,  # noqa: E712
            Event.end_date >= local_today(),
        )
        .sort("+start_date")
        .to_list()
    )
    return [serialize_event(e) for e in events]
