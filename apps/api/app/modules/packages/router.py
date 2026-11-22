"""Packages public router – returns full published packages sorted by order."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.errors import NotFoundError
from app.modules.packages.models import Package, PackageStatus

router = APIRouter(prefix="/packages", tags=["packages"])


def serialize_package(p: Package) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "title": p.title,
        "slug": p.slug,
        "summary": p.summary,
        "description_html": p.description_html,
        "duration_minutes": p.duration_minutes,
        "difficulty": p.difficulty.value,
        "min_age": p.min_age,
        "capacity_per_slot": p.capacity_per_slot,
        "slots": p.slots,
        "pricing": p.pricing,
        "inclusions": p.inclusions,
        "exclusions": p.exclusions,
        "itinerary": p.itinerary,
        "images": p.images,
        "youtube_urls": p.youtube_urls,
        "seo": p.seo,
        "status": p.status.value,
        "order": p.order,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
    }


@router.get("")
async def list_packages() -> list[dict[str, Any]]:
    packages = (
        await Package.find(Package.status == PackageStatus.PUBLISHED)
        .sort("+order", "-created_at")
        .to_list()
    )
    return [serialize_package(p) for p in packages]


@router.get("/{slug}")
async def get_package(slug: str) -> dict[str, Any]:
    p = await Package.find_one(Package.slug == slug, Package.status == PackageStatus.PUBLISHED)
    if p is None:
        raise NotFoundError("Package not found")
    return serialize_package(p)
