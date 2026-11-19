"""Stub router for admin_auth – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/", tags=["admin-auth"])


@router.get("")
async def list_admin_auth() -> list[dict]:
    return []
