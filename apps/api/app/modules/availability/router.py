"""Availability public router – check slot capacity."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter

from app.modules.packages.models import SlotInventory

router = APIRouter(prefix="/availability", tags=["availability"])


@router.get("")
async def get_availability(package_id: str, start_date: date, end_date: date) -> list[dict]:
    slots = await SlotInventory.find(
        SlotInventory.package_id == package_id,
        SlotInventory.date >= start_date,
        SlotInventory.date <= end_date,
    ).to_list()
    return [
        {
            "date": str(s.date),
            "slot": s.slot,
            "available": s.capacity - s.booked - s.held,
            "capacity": s.capacity,
        }
        for s in slots
    ]

