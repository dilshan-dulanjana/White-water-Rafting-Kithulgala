"""Stub router for events – full implementation in a future task."""
from __future__ import annotations
from fastapi import APIRouter

router = APIRouter(prefix="/events", tags=["events"])


@router.get("")
async def list_events() -> list[dict]:
    return []
