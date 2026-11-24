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


DEFAULT_ACTIVITIES = [
    {
        "name": "White Water Rafting",
        "slug": "white-water-rafting",
        "description": "5 km thrilling ride through 5 major rapids & 4 minor rapids on the Kelani River.",
        "images": [{"url": "https://images.unsplash.com/photo-1506905925346-21bda4d32df4?w=600&q=80", "alt": "White Water Rafting"}],
        "duration_minutes": 120,
        "difficulty": "MODERATE",
        "price_local": 450000,
        "price_foreign": 3500,
        "is_active": True,
        "order": 0,
    },
    {
        "name": "Waterfall Canyoning",
        "slug": "waterfall-canyoning",
        "description": "Slide down natural rock water slides and jump into crystal-clear jungle pools.",
        "images": [{"url": "https://images.unsplash.com/photo-1534009916851-c89aeb90e5b3?w=600&q=80", "alt": "Waterfall Canyoning"}],
        "duration_minutes": 90,
        "difficulty": "HARD",
        "price_local": 350000,
        "price_foreign": 2800,
        "is_active": True,
        "order": 1,
    },
    {
        "name": "Confidence Jump & Stream Sliding",
        "slug": "confidence-jump",
        "description": "Safe guided rock jumps and natural river sliding in Kithulgala rainforest.",
        "images": [{"url": "https://images.unsplash.com/photo-1544551763-46a013bb70d5?w=600&q=80", "alt": "Confidence Jump"}],
        "duration_minutes": 60,
        "difficulty": "EASY",
        "price_local": 250000,
        "price_foreign": 2000,
        "is_active": True,
        "order": 2,
    },
]


@router.get("")
async def list_activities() -> list[dict[str, Any]]:
    total = await Activity.count()
    if total == 0:
        for data in DEFAULT_ACTIVITIES:
            await Activity(**data).insert()
    items = (
        await Activity.find(Activity.is_active == True)  # noqa: E712
        .sort("+order", "-created_at")
        .to_list()
    )
    return [serialize_activity(a) for a in items]
