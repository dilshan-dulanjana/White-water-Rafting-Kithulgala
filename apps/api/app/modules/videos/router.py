"""Stub router for videos – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("")
async def list_videos() -> list[dict]:
    return []
