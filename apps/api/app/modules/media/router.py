"""Stub router for media – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/gallery", tags=["media"])


@router.get("")
async def list_media() -> list[dict]:
    return []
