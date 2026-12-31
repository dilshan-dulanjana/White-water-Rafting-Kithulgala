"""Published packages."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.errors import NotFoundError
from app.modules.packages.models import Package, PackageStatus

router = APIRouter(prefix="/packages", tags=["packages"])


def serialize_package(p: Package) -> dict[str, Any]:
    return {**p.model_dump(mode="json", exclude={"id", "revision_id"}), "id": str(p.id)}


@router.get("")
async def list_packages() -> list[dict[str, Any]]:
    items = await Package.find(Package.status == PackageStatus.PUBLISHED).sort("+order", "-created_at").to_list()
    return [serialize_package(p) for p in items]


@router.get("/{slug}")
async def get_package(slug: str) -> dict[str, Any]:
    p = await Package.find_one(Package.slug == slug, Package.status == PackageStatus.PUBLISHED)
    if p is None:
        raise NotFoundError("Package not found")
    return serialize_package(p)
