"""Public landing-page content."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.errors import NotFoundError
from app.modules.content.models import Faq, PageSection, Post, PostStatus, Review
from app.modules.content.sections_defaults import SECTIONS, load_section
from app.modules.content.serializers import faq_out, post_out, public_review_out

router = APIRouter(prefix="/content", tags=["content"])


@router.get("/sections")
async def all_sections() -> dict[str, Any]:
    saved = {d.key: d.data for d in await PageSection.find_all().to_list()}
    return {key: load_section(key, saved.get(key)) for key in SECTIONS}


@router.get("/faqs")
async def list_faqs() -> list[dict[str, Any]]:
    faqs = await Faq.find(Faq.is_active == True).sort("+order").to_list()  # noqa: E712
    return [faq_out(f) for f in faqs]


@router.get("/reviews")
async def list_reviews() -> list[dict[str, Any]]:
    """Only reviews the Admin has approved by featuring them."""
    reviews = await Review.find(Review.is_featured == True).sort("-created_at").limit(50).to_list()  # noqa: E712
    return [public_review_out(r) for r in reviews]


@router.get("/posts")
async def list_posts() -> list[dict[str, Any]]:
    posts = await Post.find(Post.status == PostStatus.PUBLISHED).sort("-published_at").limit(100).to_list()
    return [post_out(p) for p in posts]


@router.get("/posts/{slug}")
async def get_post(slug: str) -> dict[str, Any]:
    post = await Post.find_one(Post.slug == slug, Post.status == PostStatus.PUBLISHED)
    if post is None:
        raise NotFoundError("Post not found")
    return post_out(post)
