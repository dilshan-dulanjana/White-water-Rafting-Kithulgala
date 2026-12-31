"""Package management."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

import nh3
from fastapi import APIRouter, Depends, status
from pydantic import AfterValidator, BaseModel, Field, model_validator

from app.core.content_types import ImageIn, Line
from app.core.crud import apply_changes, patch_data, published, unique_slug
from app.core.deps import CONTENT_ROLES, get_or_404, require_roles
from app.core.validators import SafeUrl
from app.modules.packages.models import DifficultyLevel, Package, PackageStatus
from app.modules.packages.router import serialize_package
from app.modules.users.models import User

router = APIRouter(prefix="/packages", tags=["admin-packages"])
editor = require_roles(*CONTENT_ROLES)

CURRENCY = {"LOCAL": "LKR", "FOREIGN": "USD"}


class PriceIn(BaseModel):
    audience: Literal["LOCAL", "FOREIGN"]
    age_group: Literal["ADULT", "CHILD"]
    currency: str = ""  # always derived from the audience
    amount: int = Field(ge=0)  # minor units

    @model_validator(mode="after")
    def _set_currency(self) -> Self:
        self.currency = CURRENCY[self.audience]
        return self


def _one_price_each(prices: list[PriceIn]) -> list[PriceIn]:
    keys = [(p.audience, p.age_group) for p in prices]
    if len(keys) != len(set(keys)):
        raise ValueError("Enter each price only once")
    return prices


Pricing = Annotated[list[PriceIn], AfterValidator(_one_price_each)]


class PackageIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    slug: str | None = Field(default=None, max_length=160)
    summary: str = Field(default="", max_length=400)
    description_html: str = Field(default="", max_length=30_000)
    duration_minutes: int = Field(default=120, ge=15, le=1440)
    difficulty: DifficultyLevel = DifficultyLevel.MODERATE
    min_age: int = Field(default=12, ge=3, le=99)
    pricing: Pricing = Field(default_factory=list)
    inclusions: list[Line] = Field(default_factory=list, max_length=40)
    exclusions: list[Line] = Field(default_factory=list, max_length=40)
    itinerary: list[Line] = Field(default_factory=list, max_length=40)
    images: list[ImageIn] = Field(default_factory=list, max_length=20)
    youtube_urls: list[SafeUrl] = Field(default_factory=list, max_length=10)
    status: PackageStatus = PackageStatus.DRAFT
    order: int = 0


class PackagePatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    slug: str | None = Field(default=None, max_length=160)
    summary: str | None = Field(default=None, max_length=400)
    description_html: str | None = Field(default=None, max_length=30_000)
    duration_minutes: int | None = Field(default=None, ge=15, le=1440)
    difficulty: DifficultyLevel | None = None
    min_age: int | None = Field(default=None, ge=3, le=99)
    pricing: Pricing | None = None
    inclusions: list[Line] | None = Field(default=None, max_length=40)
    exclusions: list[Line] | None = Field(default=None, max_length=40)
    itinerary: list[Line] | None = Field(default=None, max_length=40)
    images: list[ImageIn] | None = Field(default=None, max_length=20)
    youtube_urls: list[SafeUrl] | None = Field(default=None, max_length=10)
    status: PackageStatus | None = None
    order: int | None = None


@router.get("")
async def list_packages(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [serialize_package(p) for p in await Package.find_all().sort("+order", "-created_at").to_list()]


@router.get("/{package_id}")
async def get_package(package_id: str, user: User = Depends(editor)) -> dict[str, Any]:
    return serialize_package(await get_or_404(Package, package_id, "Package"))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_package(payload: PackageIn, user: User = Depends(editor)) -> dict[str, Any]:
    data = payload.model_dump()
    data["slug"] = await unique_slug(Package, payload.slug or payload.title)
    data["description_html"] = nh3.clean(data["description_html"])
    item = Package(**data)
    await item.insert()
    await published("CREATE_PACKAGE", "package", item.id, user)
    return serialize_package(item)


@router.patch("/{package_id}")
async def update_package(package_id: str, payload: PackagePatch, user: User = Depends(editor)) -> dict[str, Any]:
    item = await get_or_404(Package, package_id, "Package")
    changes = patch_data(payload)
    if changes.get("slug"):
        changes["slug"] = await unique_slug(Package, changes["slug"], item.id)
    else:
        changes.pop("slug", None)
    if "description_html" in changes:
        changes["description_html"] = nh3.clean(changes["description_html"])
    await apply_changes(item, changes)
    await published("UPDATE_PACKAGE", "package", item.id, user)
    return serialize_package(item)


@router.delete("/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_package(package_id: str, user: User = Depends(editor)) -> None:
    item = await get_or_404(Package, package_id, "Package")
    await item.delete()
    await published("DELETE_PACKAGE", "package", package_id, user)
