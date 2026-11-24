"""Admin packages router – full CRUD for rafting packages."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import nh3
from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, status
from pydantic import BaseModel, Field
from slugify import slugify

from app.core.deps import CONTENT_ROLES, require_roles, trigger_revalidation
from app.core.errors import ConflictError, NotFoundError
from app.modules.audit.service import log_action
from app.modules.packages.models import DifficultyLevel, Package, PackageStatus
from app.modules.packages.router import serialize_package
from app.modules.users.models import User

router = APIRouter(prefix="/packages", tags=["admin-packages"])


class PackageIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    slug: str | None = None
    summary: str = ""
    description_html: str = ""
    duration_minutes: int = Field(default=120, ge=15, le=1440)
    difficulty: DifficultyLevel = DifficultyLevel.MODERATE
    min_age: int = Field(default=12, ge=3, le=99)
    capacity_per_slot: int = Field(default=20, ge=1, le=200)
    slots: list[str] = Field(default_factory=lambda: ["08:00", "12:00", "15:00"])
    pricing: list[dict[str, Any]] = Field(default_factory=list)
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    itinerary: list[str] = Field(default_factory=list)
    images: list[dict[str, Any]] = Field(default_factory=list)
    youtube_urls: list[str] = Field(default_factory=list)
    status: PackageStatus = PackageStatus.DRAFT
    order: int = 0


class PackagePatch(BaseModel):
    title: str | None = None
    slug: str | None = None
    summary: str | None = None
    description_html: str | None = None
    duration_minutes: int | None = None
    difficulty: DifficultyLevel | None = None
    min_age: int | None = None
    capacity_per_slot: int | None = None
    slots: list[str] | None = None
    pricing: list[dict[str, Any]] | None = None
    inclusions: list[str] | None = None
    exclusions: list[str] | None = None
    itinerary: list[str] | None = None
    images: list[dict[str, Any]] | None = None
    youtube_urls: list[str] | None = None
    status: PackageStatus | None = None
    order: int | None = None


@router.get("")
async def admin_list_packages(
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    packages = await Package.find_all().sort("+order", "-created_at").to_list()
    return [serialize_package(p) for p in packages]


@router.get("/{package_id}")
async def admin_get_package(
    package_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(package_id):
        raise NotFoundError("Package not found")
    p = await Package.get(PydanticObjectId(package_id))
    if p is None:
        raise NotFoundError("Package not found")
    return serialize_package(p)


@router.post("", status_code=status.HTTP_201_CREATED)
async def admin_create_package(
    payload: PackageIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    slug = slugify(payload.slug or payload.title)
    if await Package.find_one(Package.slug == slug):
        raise ConflictError(f"Package with slug '{slug}' already exists")
    data = payload.model_dump()
    data["slug"] = slug
    data["description_html"] = nh3.clean(data["description_html"])
    pkg = Package(**data)
    await pkg.insert()
    await log_action("CREATE_PACKAGE", "package", str(pkg.id), str(user.id), "admin")
    trigger_revalidation(["content"])
    return serialize_package(pkg)


@router.patch("/{package_id}")
async def admin_update_package(
    package_id: str,
    payload: PackagePatch,
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(package_id):
        raise NotFoundError("Package not found")
    pkg = await Package.get(PydanticObjectId(package_id))
    if pkg is None:
        raise NotFoundError("Package not found")
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        new_slug = slugify(data["slug"])
        existing = await Package.find_one(Package.slug == new_slug)
        if existing and str(existing.id) != package_id:
            raise ConflictError(f"Package with slug '{new_slug}' already exists")
        data["slug"] = new_slug
    if "description_html" in data and data["description_html"] is not None:
        data["description_html"] = nh3.clean(data["description_html"])
    for k, v in data.items():
        setattr(pkg, k, v)
    pkg.updated_at = datetime.now(UTC)
    await pkg.save()
    await log_action("UPDATE_PACKAGE", "package", str(pkg.id), str(user.id), "admin")
    trigger_revalidation(["content"])
    return serialize_package(pkg)


@router.delete("/{package_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_package(
    package_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(package_id):
        raise NotFoundError("Package not found")
    pkg = await Package.get(PydanticObjectId(package_id))
    if pkg is None:
        raise NotFoundError("Package not found")
    await pkg.delete()
    await log_action("DELETE_PACKAGE", "package", package_id, str(user.id), "admin")
    trigger_revalidation(["content"])
