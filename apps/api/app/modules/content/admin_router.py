"""Stub router for admin_content – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/content", tags=["admin-content"])


@router.get("")
async def list_admin_content() -> list[dict]:
    return []
