"""Stub router for admin_reports – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/reports", tags=["admin-reports"])


@router.get("")
async def list_admin_reports() -> list[dict]:
    return []
