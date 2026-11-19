"""Stub router for admin_availability – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/availability", tags=["admin-availability"])


@router.get("")
async def list_admin_availability() -> list[dict]:
    return []
