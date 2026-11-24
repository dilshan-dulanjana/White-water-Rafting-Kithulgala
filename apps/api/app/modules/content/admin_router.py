"""Admin content router – CRUD for landing page sections, FAQs, reviews, and blog posts."""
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
from app.modules.content.models import Faq, PageSection, Post, PostStatus, Review
from app.modules.content.sections_defaults import (
    DEFAULT_SECTIONS,
    get_default_section,
    validate_section_data,
)
from app.modules.users.models import User

router = APIRouter(prefix="/content", tags=["admin-content"])


# ── Landing page sections ────────────────────────────────────────────────────
@router.get("/sections")
async def admin_list_sections(
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    docs = await PageSection.find_all().to_list()
    by_key = {d.key: d for d in docs}
    items: list[dict[str, Any]] = []
    for key in DEFAULT_SECTIONS:
        doc = by_key.get(key)
        base = get_default_section(key)
        if doc and isinstance(doc.data, dict):
            base.update(doc.data)
        items.append(
            {
                "key": key,
                "data": base,
                "updated_at": doc.updated_at.isoformat() if doc else None,
                "updated_by": doc.updated_by if doc else "",
            }
        )
    return items


@router.put("/sections/{key}")
async def admin_upsert_section(
    key: str,
    payload: dict[str, Any],
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> dict[str, Any]:
    if key not in DEFAULT_SECTIONS:
        raise NotFoundError(f"Unknown section key '{key}'")
    validated = validate_section_data(key, payload)
    now = datetime.now(UTC)
    doc = await PageSection.find_one(PageSection.key == key)
    if doc is None:
        doc = PageSection(key=key, data=validated, updated_at=now, updated_by=str(user.email))
        await doc.insert()
    else:
        doc.data = validated
        doc.updated_at = now
        doc.updated_by = str(user.email)
        await doc.save()

    await log_action(
        action="UPDATE_SECTION",
        resource_type="page_section",
        resource_id=key,
        actor_id=str(user.id),
        actor_type="admin",
    )
    trigger_revalidation(["content"])
    return {
        "key": doc.key,
        "data": doc.data,
        "updated_at": doc.updated_at.isoformat(),
        "updated_by": doc.updated_by,
    }


# ── FAQs ─────────────────────────────────────────────────────────────────────
class FaqIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    answer: str = Field(min_length=1, max_length=3000)
    category: str = "general"
    order: int = 0
    is_active: bool = True


class FaqPatch(BaseModel):
    question: str | None = None
    answer: str | None = None
    category: str | None = None
    order: int | None = None
    is_active: bool | None = None


def _faq_out(f: Faq) -> dict[str, Any]:
    return {
        "id": str(f.id),
        "question": f.question,
        "answer": f.answer or f.answer_html,
        "category": f.category,
        "order": f.order,
        "is_active": f.is_active,
    }


@router.get("/faqs")
async def admin_list_faqs(user: User = Depends(require_roles(*CONTENT_ROLES))) -> list[dict[str, Any]]:
    faqs = await Faq.find_all().sort("+order").to_list()
    return [_faq_out(f) for f in faqs]


@router.post("/faqs", status_code=status.HTTP_201_CREATED)
async def admin_create_faq(
    payload: FaqIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    faq = Faq(**payload.model_dump())
    await faq.insert()
    trigger_revalidation(["content"])
    return _faq_out(faq)


@router.patch("/faqs/{faq_id}")
async def admin_update_faq(
    faq_id: str, payload: FaqPatch, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(faq_id):
        raise NotFoundError("FAQ not found")
    faq = await Faq.get(PydanticObjectId(faq_id))
    if faq is None:
        raise NotFoundError("FAQ not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(faq, k, v)
    faq.updated_at = datetime.now(UTC)
    await faq.save()
    trigger_revalidation(["content"])
    return _faq_out(faq)


@router.delete("/faqs/{faq_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_faq(
    faq_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(faq_id):
        raise NotFoundError("FAQ not found")
    faq = await Faq.get(PydanticObjectId(faq_id))
    if faq is None:
        raise NotFoundError("FAQ not found")
    await faq.delete()
    trigger_revalidation(["content"])


# ── Reviews ──────────────────────────────────────────────────────────────────
class ReviewIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    country: str = ""
    rating: int = Field(ge=1, le=5, default=5)
    comment: str = Field(min_length=2, max_length=2000)
    package_id: str | None = None
    is_featured: bool = False
    is_verified: bool = True
    source: str = "manual"


class ReviewPatch(BaseModel):
    customer_name: str | None = None
    country: str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = None
    package_id: str | None = None
    is_featured: bool | None = None
    is_verified: bool | None = None
    source: str | None = None


def _review_out(r: Review) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "customer_name": r.customer_name,
        "country": r.country,
        "rating": r.rating,
        "comment": r.comment,
        "package_id": r.package_id,
        "is_featured": r.is_featured,
        "is_verified": r.is_verified,
        "source": r.source,
        "created_at": r.created_at.isoformat(),
    }


@router.get("/reviews")
async def admin_list_reviews(
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    reviews = await Review.find_all().sort("-created_at").to_list()
    return [_review_out(r) for r in reviews]


@router.post("/reviews", status_code=status.HTTP_201_CREATED)
async def admin_create_review(
    payload: ReviewIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    review = Review(**payload.model_dump())
    await review.insert()
    trigger_revalidation(["content"])
    return _review_out(review)


@router.patch("/reviews/{review_id}")
async def admin_update_review(
    review_id: str, payload: ReviewPatch, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(review_id):
        raise NotFoundError("Review not found")
    review = await Review.get(PydanticObjectId(review_id))
    if review is None:
        raise NotFoundError("Review not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(review, k, v)
    await review.save()
    trigger_revalidation(["content"])
    return _review_out(review)


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_review(
    review_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(review_id):
        raise NotFoundError("Review not found")
    review = await Review.get(PydanticObjectId(review_id))
    if review is None:
        raise NotFoundError("Review not found")
    await review.delete()
    trigger_revalidation(["content"])


# ── Blog Posts ───────────────────────────────────────────────────────────────
class PostIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    slug: str | None = None
    summary: str = ""
    content_html: str = ""
    cover_image: str = ""
    tags: list[str] = Field(default_factory=list)
    author: str = "Kithulgala Team"
    status: PostStatus = PostStatus.DRAFT


class PostPatch(BaseModel):
    title: str | None = None
    slug: str | None = None
    summary: str | None = None
    content_html: str | None = None
    cover_image: str | None = None
    tags: list[str] | None = None
    author: str | None = None
    status: PostStatus | None = None


def _post_out(p: Post) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "title": p.title,
        "slug": p.slug,
        "summary": p.summary,
        "content_html": p.content_html,
        "cover_image": p.cover_image,
        "tags": p.tags,
        "author": p.author,
        "status": p.status.value,
        "published_at": p.published_at.isoformat() if p.published_at else None,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
    }


@router.get("/posts")
async def admin_list_posts(
    user: User = Depends(require_roles(*CONTENT_ROLES)),
) -> list[dict[str, Any]]:
    posts = await Post.find_all().sort("-created_at").to_list()
    return [_post_out(p) for p in posts]


@router.post("/posts", status_code=status.HTTP_201_CREATED)
async def admin_create_post(
    payload: PostIn, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    slug = slugify(payload.slug or payload.title)
    if await Post.find_one(Post.slug == slug):
        raise ConflictError(f"Post with slug '{slug}' already exists")
    now = datetime.now(UTC)
    post = Post(
        title=payload.title,
        slug=slug,
        summary=payload.summary,
        content_html=nh3.clean(payload.content_html),
        cover_image=payload.cover_image,
        tags=payload.tags,
        author=payload.author,
        status=payload.status,
        published_at=now if payload.status == PostStatus.PUBLISHED else None,
    )
    await post.insert()
    trigger_revalidation(["content"])
    return _post_out(post)


@router.patch("/posts/{post_id}")
async def admin_update_post(
    post_id: str, payload: PostPatch, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> dict[str, Any]:
    if not PydanticObjectId.is_valid(post_id):
        raise NotFoundError("Post not found")
    post = await Post.get(PydanticObjectId(post_id))
    if post is None:
        raise NotFoundError("Post not found")
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        new_slug = slugify(data["slug"])
        existing = await Post.find_one(Post.slug == new_slug)
        if existing and str(existing.id) != post_id:
            raise ConflictError(f"Post with slug '{new_slug}' already exists")
        data["slug"] = new_slug
    if "content_html" in data and data["content_html"] is not None:
        data["content_html"] = nh3.clean(data["content_html"])
    for k, v in data.items():
        setattr(post, k, v)
    if post.status == PostStatus.PUBLISHED and post.published_at is None:
        post.published_at = datetime.now(UTC)
    post.updated_at = datetime.now(UTC)
    await post.save()
    trigger_revalidation(["content"])
    return _post_out(post)


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def admin_delete_post(
    post_id: str, user: User = Depends(require_roles(*CONTENT_ROLES))
) -> None:
    if not PydanticObjectId.is_valid(post_id):
        raise NotFoundError("Post not found")
    post = await Post.get(PydanticObjectId(post_id))
    if post is None:
        raise NotFoundError("Post not found")
    await post.delete()
    trigger_revalidation(["content"])
