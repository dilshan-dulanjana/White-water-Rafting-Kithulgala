"""Stub router for admin_users – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/users", tags=["admin-users"])


@router.get("")
async def list_admin_users() -> list[dict]:
    return []
