"""Stub router for admin_bookings – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/bookings", tags=["admin-bookings"])


@router.get("")
async def list_admin_bookings() -> list[dict]:
    return []
