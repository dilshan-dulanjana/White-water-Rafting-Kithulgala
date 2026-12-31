"""Public list of bookable activities."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.modules.activities.models import Activity

router = APIRouter(prefix="/activities", tags=["activities"])


def serialize_activity(a: Activity) -> dict[str, Any]:
    return {**a.model_dump(mode="json", exclude={"id", "revision_id"}), "id": str(a.id)}


@router.get("")
async def list_activities() -> list[dict[str, Any]]:
    items = await Activity.find(Activity.is_active == True).sort("+order", "-created_at").to_list()  # noqa: E712
    return [serialize_activity(a) for a in items]
