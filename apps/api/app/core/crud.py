"""Shared pieces of the content CRUD routers."""

from __future__ import annotations

from typing import Any

from beanie import Document
from pydantic import BaseModel
from slugify import slugify

from app.core.deps import trigger_revalidation
from app.core.errors import ConflictError, UnprocessableError
from app.core.time import utcnow
from app.modules.audit.service import log_action
from app.modules.users.models import User


async def unique_slug(model: type[Document], text: str, own_id: object = None) -> str:
    slug = slugify(text)[:120]
    if not slug:
        raise UnprocessableError("Use at least one letter or number in the name")
    existing = await model.find_one({"slug": slug})
    if existing and existing.id != own_id:
        raise ConflictError(f"Another item already uses the web address '{slug}'")
    return slug


async def apply_changes(doc: Document, changes: dict[str, Any]) -> None:
    for field, value in changes.items():
        setattr(doc, field, value)
    if "updated_at" in type(doc).model_fields:
        doc.updated_at = utcnow()
    await doc.save()


def patch_data(payload: BaseModel) -> dict[str, Any]:
    """Only the fields the client sent; an explicit null means "leave as is"."""
    return payload.model_dump(exclude_unset=True, exclude_none=True)


async def published(action: str, kind: str, doc_id: object, user: User) -> None:
    """After every content change: audit it and refresh the public site."""
    await log_action(action, kind, str(doc_id), str(user.id), "admin")
    trigger_revalidation()
