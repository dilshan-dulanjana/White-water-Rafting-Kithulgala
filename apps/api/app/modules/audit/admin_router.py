"""Stub router for admin_audit – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/audit-logs", tags=["admin-audit"])


@router.get("")
async def list_admin_audit() -> list[dict]:
    return []
