"""Close and reopen dates or departure times."""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.core.deps import BOOKING_ROLES, get_or_404, require_roles
from app.core.validators import SlotTime
from app.modules.audit.service import log_action
from app.modules.availability.models import BlockedSlot
from app.modules.users.models import User

router = APIRouter(prefix="/availability/blocked", tags=["admin-availability"])
staff = require_roles(*BOOKING_ROLES)


class BlockSlotIn(BaseModel):
    date: dt.date
    slot: Literal["ALL"] | SlotTime = "ALL"
    reason: str = Field(default="", max_length=200)


def _out(b: BlockedSlot) -> dict[str, Any]:
    return {"id": str(b.id), "date": b.date.isoformat(), "slot": b.slot, "reason": b.reason, "created_by": b.created_by}


@router.get("")
async def list_blocked(user: User = Depends(staff)) -> list[dict[str, Any]]:
    return [_out(b) for b in await BlockedSlot.find_all().sort("+date").to_list()]


@router.post("", status_code=status.HTTP_201_CREATED)
async def block(payload: BlockSlotIn, user: User = Depends(staff)) -> dict[str, Any]:
    item = await BlockedSlot.find_one(BlockedSlot.date == payload.date, BlockedSlot.slot == payload.slot)
    if item is None:
        item = BlockedSlot(**payload.model_dump(), created_by=str(user.email))
    item.reason = payload.reason
    await item.save()
    await log_action(
        "BLOCK_SLOT",
        "availability",
        str(item.id),
        str(user.id),
        "admin",
        metadata={"date": item.date.isoformat(), "slot": item.slot},
    )
    return _out(item)


@router.delete("/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unblock(block_id: str, user: User = Depends(staff)) -> None:
    item = await get_or_404(BlockedSlot, block_id, "Closed time")
    await item.delete()
    await log_action(
        "UNBLOCK_SLOT",
        "availability",
        block_id,
        str(user.id),
        "admin",
        metadata={"date": item.date.isoformat(), "slot": item.slot},
    )
