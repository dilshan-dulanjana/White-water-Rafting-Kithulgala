"""Stub router for admin_events – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/events", tags=["admin-events"])


@router.get("")
async def list_admin_events() -> list[dict]:
    return []
