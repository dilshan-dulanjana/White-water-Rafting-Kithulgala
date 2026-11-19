"""Stub router for admin_settings – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/settings", tags=["admin-settings"])


@router.get("")
async def list_admin_settings() -> list[dict]:
    return []
