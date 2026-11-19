"""Stub router for admin_customers – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/customers", tags=["admin-customers"])


@router.get("")
async def list_admin_customers() -> list[dict]:
    return []
