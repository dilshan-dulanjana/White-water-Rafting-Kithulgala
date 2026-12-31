from __future__ import annotations

from typing import Any

from app.modules.content.models import Faq, Post, Review


def _dump(doc: Faq | Review | Post, exclude: set[str] | None = None) -> dict[str, Any]:
    return {**doc.model_dump(mode="json", exclude={"id", "revision_id", *(exclude or set())}), "id": str(doc.id)}


def faq_out(f: Faq) -> dict[str, Any]:
    return _dump(f)


def review_out(r: Review) -> dict[str, Any]:
    return _dump(r)


def public_review_out(r: Review) -> dict[str, Any]:
    return _dump(r, {"booking_id", "is_featured"})


def post_out(p: Post) -> dict[str, Any]:
    return _dump(p)
