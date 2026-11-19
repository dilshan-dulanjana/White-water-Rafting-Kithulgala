"""Stub router for settings – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def list_settings() -> list[dict]:
    return []
