"""Landing page, FAQ, review and blog management."""

from __future__ import annotations

from typing import Any, Literal

import nh3
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.content_types import Line
from app.core.crud import apply_changes, patch_data, published, unique_slug
from app.core.deps import CONTENT_ROLES, get_or_404, require_roles
from app.core.errors import NotFoundError
from app.core.time import utcnow
from app.core.validators import SafeUrl
from app.modules.content.models import Faq, PageSection, Post, PostStatus, Review
from app.modules.content.sections_defaults import SECTIONS, load_section
from app.modules.content.serializers import faq_out, post_out, review_out
from app.modules.users.models import User

router = APIRouter(prefix="/content", tags=["admin-content"])
editor = require_roles(*CONTENT_ROLES)


# ── Landing page sections ─────────────────────────────────────────────────────
@router.get("/sections")
async def list_sections(user: User = Depends(editor)) -> list[dict[str, Any]]:
    saved = {d.key: d for d in await PageSection.find_all().to_list()}
    out = []
    for key in SECTIONS:
        doc = saved.get(key)
        out.append(
            {
                "key": key,
                "data": load_section(key, doc.data if doc else None),
                "updated_at": doc.updated_at.isoformat() if doc else None,
                "updated_by": doc.updated_by if doc else "",
            }
        )
    return out


@router.put("/sections/{key}")
async def save_section(key: str, payload: dict[str, Any], user: User = Depends(editor)) -> dict[str, Any]:
    if key not in SECTIONS:
        raise NotFoundError("Unknown section")
    data = SECTIONS[key].model_validate(payload).model_dump()
    now = utcnow()
    await PageSection.get_pymongo_collection().update_one(
        {"key": key},
        {"$set": {"data": data, "updated_at": now, "updated_by": str(user.email)}},
        upsert=True,
    )
    await published("UPDATE_SECTION", "page_section", key, user)
    return {"key": key, "data": data, "updated_at": now.isoformat(), "updated_by": str(user.email)}


# ── FAQs ──────────────────────────────────────────────────────────────────────
class FaqIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    answer: str = Field(min_length=1, max_length=3000)
    category: str = Field(default="general", max_length=60)
    order: int = 0
    is_active: bool = True


class FaqPatch(BaseModel):
    question: str | None = Field(default=None, min_length=3, max_length=300)
    answer: str | None = Field(default=None, min_length=1, max_length=3000)
    category: str | None = Field(default=None, max_length=60)
    order: int | None = None
    is_active: bool | None = None


@router.get("/faqs")
async def list_faqs(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [faq_out(f) for f in await Faq.find_all().sort("+order").to_list()]


@router.post("/faqs", status_code=status.HTTP_201_CREATED)
async def create_faq(payload: FaqIn, user: User = Depends(editor)) -> dict[str, Any]:
    faq = Faq(**payload.model_dump())
    await faq.insert()
    await published("CREATE_FAQ", "faq", faq.id, user)
    return faq_out(faq)


@router.patch("/faqs/{faq_id}")
async def update_faq(faq_id: str, payload: FaqPatch, user: User = Depends(editor)) -> dict[str, Any]:
    faq = await get_or_404(Faq, faq_id, "Question")
    await apply_changes(faq, patch_data(payload))
    await published("UPDATE_FAQ", "faq", faq_id, user)
    return faq_out(faq)


@router.delete("/faqs/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_faq(faq_id: str, user: User = Depends(editor)) -> None:
    await (await get_or_404(Faq, faq_id, "Question")).delete()
    await published("DELETE_FAQ", "faq", faq_id, user)


# ── Reviews ───────────────────────────────────────────────────────────────────
class ReviewIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    country: str = Field(default="", max_length=80)
    rating: int = Field(default=5, ge=1, le=5)
    comment: str = Field(min_length=2, max_length=2000)
    is_featured: bool = False
    source: Literal["manual", "google", "tripadvisor"] = "manual"


class ReviewPatch(BaseModel):
    """Staff choose which reviews to show. They cannot rewrite what a guest said."""

    is_featured: bool


@router.get("/reviews")
async def list_reviews(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [review_out(r) for r in await Review.find_all().sort("-created_at").to_list()]


@router.post("/reviews", status_code=status.HTTP_201_CREATED)
async def create_review(payload: ReviewIn, user: User = Depends(editor)) -> dict[str, Any]:
    # Typed in by staff, so never marked as a verified trip.
    review = Review(**payload.model_dump(), is_verified=False)
    await review.insert()
    await published("CREATE_REVIEW", "review", review.id, user)
    return review_out(review)


@router.patch("/reviews/{review_id}")
async def update_review(review_id: str, payload: ReviewPatch, user: User = Depends(editor)) -> dict[str, Any]:
    review = await get_or_404(Review, review_id, "Review")
    await apply_changes(review, payload.model_dump())
    await published("UPDATE_REVIEW", "review", review_id, user)
    return review_out(review)


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(review_id: str, user: User = Depends(editor)) -> None:
    await (await get_or_404(Review, review_id, "Review")).delete()
    await published("DELETE_REVIEW", "review", review_id, user)


# ── Blog ──────────────────────────────────────────────────────────────────────
class PostIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    slug: str | None = Field(default=None, max_length=200)
    summary: str = Field(default="", max_length=500)
    content_html: str = Field(default="", max_length=100_000)
    cover_image: SafeUrl = ""
    tags: list[Line] = Field(default_factory=list, max_length=20)
    author: str = Field(default="Kithulgala Rafting", max_length=120)
    status: PostStatus = PostStatus.DRAFT


class PostPatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    slug: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=500)
    content_html: str | None = Field(default=None, max_length=100_000)
    cover_image: SafeUrl | None = None
    tags: list[Line] | None = Field(default=None, max_length=20)
    author: str | None = Field(default=None, max_length=120)
    status: PostStatus | None = None


@router.get("/posts")
async def list_posts(user: User = Depends(editor)) -> list[dict[str, Any]]:
    return [post_out(p) for p in await Post.find_all().sort("-created_at").to_list()]


@router.post("/posts", status_code=status.HTTP_201_CREATED)
async def create_post(payload: PostIn, user: User = Depends(editor)) -> dict[str, Any]:
    data = payload.model_dump()
    data["slug"] = await unique_slug(Post, payload.slug or payload.title)
    data["content_html"] = nh3.clean(data["content_html"])
    data["published_at"] = utcnow() if payload.status == PostStatus.PUBLISHED else None
    post = Post(**data)
    await post.insert()
    await published("CREATE_POST", "post", post.id, user)
    return post_out(post)


@router.patch("/posts/{post_id}")
async def update_post(post_id: str, payload: PostPatch, user: User = Depends(editor)) -> dict[str, Any]:
    post = await get_or_404(Post, post_id, "Post")
    changes = patch_data(payload)
    if changes.get("slug"):
        changes["slug"] = await unique_slug(Post, changes["slug"], post.id)
    else:
        changes.pop("slug", None)
    if "content_html" in changes:
        changes["content_html"] = nh3.clean(changes["content_html"])
    if changes.get("status") == PostStatus.PUBLISHED and post.published_at is None:
        changes["published_at"] = utcnow()
    await apply_changes(post, changes)
    await published("UPDATE_POST", "post", post_id, user)
    return post_out(post)


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(post_id: str, user: User = Depends(editor)) -> None:
    await (await get_or_404(Post, post_id, "Post")).delete()
    await published("DELETE_POST", "post", post_id, user)
