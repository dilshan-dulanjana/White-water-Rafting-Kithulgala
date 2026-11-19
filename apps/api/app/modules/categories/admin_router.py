"""Stub router for admin_categories – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/categories", tags=["admin-categories"])


@router.get("")
async def list_admin_categories() -> list[dict]:
    return []
