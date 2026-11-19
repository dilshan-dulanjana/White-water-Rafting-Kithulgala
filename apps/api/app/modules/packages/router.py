"""Packages public router."""
from __future__ import annotations

from fastapi import APIRouter

from app.modules.packages.models import Package

router = APIRouter(prefix="/packages", tags=["packages"])


@router.get("")
async def list_packages() -> list[dict]:
    packages = await Package.find(Package.status == "PUBLISHED").to_list()
    return [{"id": str(p.id), "title": p.title, "slug": p.slug, "summary": p.summary, "difficulty": p.difficulty} for p in packages]


@router.get("/{slug}")
async def get_package(slug: str) -> dict:
    p = await Package.find_one(Package.slug == slug, Package.status == "PUBLISHED")
    if p is None:
        from app.core.errors import NotFoundError
        raise NotFoundError("Package not found")
    return {
        "id": str(p.id), "title": p.title, "slug": p.slug, "summary": p.summary,
        "description_html": p.description_html, "duration_minutes": p.duration_minutes,
        "difficulty": p.difficulty, "min_age": p.min_age, "capacity_per_slot": p.capacity_per_slot,
        "slots": p.slots, "pricing": p.pricing, "inclusions": p.inclusions,
        "exclusions": p.exclusions, "itinerary": p.itinerary, "images": p.images,
        "youtube_urls": p.youtube_urls, "seo": p.seo,
    }

