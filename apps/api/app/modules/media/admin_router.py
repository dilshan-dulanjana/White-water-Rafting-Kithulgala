"""Stub router for admin_media – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/media", tags=["admin-media"])


@router.get("")
async def list_admin_media() -> list[dict]:
    return []
