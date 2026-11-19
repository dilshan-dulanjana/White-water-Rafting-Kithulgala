"""Stub router for admin_packages – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/packages", tags=["admin-packages"])


@router.get("")
async def list_admin_packages() -> list[dict]:
    return []
