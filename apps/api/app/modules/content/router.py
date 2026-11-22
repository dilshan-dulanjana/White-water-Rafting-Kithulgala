"""Public content router – landing sections, FAQs, reviews, blog posts."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.core.errors import NotFoundError
from app.modules.content.models import Faq, PageSection, Post, PostStatus, Review
from app.modules.content.sections_defaults import DEFAULT_SECTIONS, get_default_section

router = APIRouter(prefix="/content", tags=["content"])


@router.get("/sections")
async def get_all_sections() -> dict[str, Any]:
    docs = await PageSection.find_all().to_list()
    by_key = {d.key: d.data for d in docs}
    result: dict[str, Any] = {}
    for key in DEFAULT_SECTIONS:
        base = get_default_section(key)
        if key in by_key and isinstance(by_key[key], dict):
            base.update(by_key[key])
        result[key] = base
    return result


@router.get("/sections/{key}")
async def get_section(key: str) -> dict[str, Any]:
    if key not in DEFAULT_SECTIONS:
        raise NotFoundError(f"Section '{key}' not found")
    doc = await PageSection.find_one(PageSection.key == key)
    base = get_default_section(key)
    if doc and isinstance(doc.data, dict):
        base.update(doc.data)
    return base


@router.get("/faqs")
async def list_faqs() -> list[dict[str, Any]]:
    faqs = await Faq.find(Faq.is_active == True).sort("+order").to_list()  # noqa: E712
    return [
        {
            "id": str(f.id),
            "question": f.question,
            "answer": f.answer or f.answer_html,
            "category": f.category,
            "order": f.order,
            "is_active": f.is_active,
        }
        for f in faqs
    ]


@router.get("/reviews")
async def list_reviews(
    featured: bool | None = Query(default=None),
    is_featured: bool | None = Query(default=None),
) -> list[dict[str, Any]]:
    want_featured = featured if featured is not None else is_featured
    query = Review.find(Review.is_featured == True) if want_featured else Review.find_all()  # noqa: E712
    reviews = await query.sort("-created_at").to_list()
    return [
        {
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
        for r in reviews
    ]


@router.get("/posts")
async def list_posts() -> list[dict[str, Any]]:
    posts = await Post.find(Post.status == PostStatus.PUBLISHED).sort("-published_at").to_list()
    return [_post_out(p) for p in posts]


@router.get("/posts/{slug}")
async def get_post(slug: str) -> dict[str, Any]:
    post = await Post.find_one(Post.slug == slug, Post.status == PostStatus.PUBLISHED)
    if post is None:
        raise NotFoundError("Post not found")
    return _post_out(post)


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
