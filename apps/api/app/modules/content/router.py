"""Stub router for content – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/content", tags=["content"])


@router.get("")
async def list_content() -> list[dict]:
    return []
