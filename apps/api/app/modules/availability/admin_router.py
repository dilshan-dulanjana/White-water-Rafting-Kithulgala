"""Admin availability router – manually block or unblock dates and time slots."""
from __future__ import annotations

from datetime import date
from typing import Any

from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, status
from pydantic import BaseModel

from app.core.deps import BOOKING_ROLES, require_roles
from app.core.errors import NotFoundError
from app.modules.availability.models import BlockedSlot
from app.modules.users.models import User

router = APIRouter(prefix="/availability", tags=["admin-availability"])


class BlockSlotIn(BaseModel):
    date: date
    slot: str = "ALL"  # "ALL" or e.g. "08:00"
    reason: str = ""


@router.get("/blocked")
async def list_blocked_slots(
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> list[dict[str, Any]]:
    items = await BlockedSlot.find_all().sort("+date").to_list()
    return [
        {
            "id": str(b.id),
            "date": b.date.isoformat(),
            "slot": b.slot,
            "reason": b.reason,
            "created_by": b.created_by,
        }
        for b in items
    ]


@router.post("/blocked", status_code=status.HTTP_201_CREATED)
async def create_blocked_slot(
    payload: BlockSlotIn,
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    existing = await BlockedSlot.find_one(
        BlockedSlot.date == payload.date,
        BlockedSlot.slot == payload.slot,
    )
    if existing:
        existing.reason = payload.reason
        await existing.save()
        item = existing
    else:
        item = BlockedSlot(
            date=payload.date,
            slot=payload.slot,
            reason=payload.reason,
            created_by=str(user.email),
        )
        await item.insert()
    return {
        "id": str(item.id),
        "date": item.date.isoformat(),
        "slot": item.slot,
        "reason": item.reason,
        "created_by": item.created_by,
    }


@router.delete("/blocked/{block_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def delete_blocked_slot(
    block_id: str,
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> None:
    if not PydanticObjectId.is_valid(block_id):
        raise NotFoundError("Blocked slot not found")
    item = await BlockedSlot.get(PydanticObjectId(block_id))
    if item is None:
        raise NotFoundError("Blocked slot not found")
    await item.delete()
