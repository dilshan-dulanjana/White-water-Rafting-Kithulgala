"""Stub router for admin_videos – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/videos", tags=["admin-videos"])


@router.get("")
async def list_admin_videos() -> list[dict]:
    return []
