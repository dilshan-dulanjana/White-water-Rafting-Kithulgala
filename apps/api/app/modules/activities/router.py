"""Public activities router – list active bookable adventure activities."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.modules.activities.models import Activity

router = APIRouter(prefix="/activities", tags=["activities"])


def serialize_activity(a: Activity) -> dict[str, Any]:
    return {
        "id": str(a.id),
        "name": a.name,
        "slug": a.slug,
        "description": a.description,
        "images": a.images,
        "duration_minutes": a.duration_minutes,
        "difficulty": a.difficulty,
        "price_local": a.price_local,
        "price_foreign": a.price_foreign,
        "is_active": a.is_active,
        "order": a.order,
        "created_at": a.created_at.isoformat(),
        "updated_at": a.updated_at.isoformat(),
    }


@router.get("")
async def list_activities() -> list[dict[str, Any]]:
    items = (
        await Activity.find(Activity.is_active == True)  # noqa: E712
        .sort("+order", "-created_at")
        .to_list()
    )
    return [serialize_activity(a) for a in items]
