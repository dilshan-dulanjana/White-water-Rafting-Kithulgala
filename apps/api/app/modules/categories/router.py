"""Stub router for categories – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
async def list_categories() -> list[dict]:
    return []
