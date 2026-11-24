"""Public availability & booking calendar router.
Only CONFIRMED bookings and admin-blocked slots mark a date/time slot unavailable.
PENDING_APPROVAL bookings do NOT block the calendar until Admin verifies & confirms them.
"""
from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from fastapi import APIRouter, Query

from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.packages.models import SlotInventory

router = APIRouter(prefix="/availability", tags=["availability"])

DEFAULT_TIME_SLOTS = ["08:00", "11:00", "14:00", "16:00"]


@router.get("/calendar")
async def get_booking_calendar(
    month: str = Query(
        default="",
        description="YYYY-MM format, defaults to current month",
    ),
) -> dict[str, Any]:
    today = date.today()
    if month and len(month) == 7 and "-" in month:
        y_str, m_str = month.split("-")
        year, mon = int(y_str), int(m_str)
    else:
        year, mon = today.year, today.month
        month = f"{year:04d}-{mon:02d}"

    _, last_day = calendar.monthrange(year, mon)
    start_d = date(year, mon, 1)
    end_d = date(year, mon, last_day)

    # ONLY CONFIRMED or COMPLETED bookings make a time slot unavailable
    confirmed = await Booking.find(
        Booking.date >= start_d,
        Booking.date <= end_d,
        {"status": {"$in": [BookingStatus.CONFIRMED.value, BookingStatus.COMPLETED.value]}},
    ).to_list()

    blocked = await BlockedSlot.find(
        BlockedSlot.date >= start_d,
        BlockedSlot.date <= end_d,
    ).to_list()

    booked_map: set[tuple[str, str]] = {(b.date.isoformat(), b.slot) for b in confirmed}
    blocked_days: set[str] = {bl.date.isoformat() for bl in blocked if bl.slot == "ALL"}
    blocked_slots: set[tuple[str, str]] = {
        (bl.date.isoformat(), bl.slot) for bl in blocked if bl.slot != "ALL"
    }

    days: list[dict[str, Any]] = []
    for day_num in range(1, last_day + 1):
        d = date(year, mon, day_num)
        d_str = d.isoformat()
        is_past = d < today
        day_slots = []
        available_count = 0
        for s in DEFAULT_TIME_SLOTS:
            is_unavail = (
                is_past
                or d_str in blocked_days
                or (d_str, s) in blocked_slots
                or (d_str, s) in booked_map
            )
            status_val = (
                "PAST"
                if is_past
                else "BLOCKED"
                if (d_str in blocked_days or (d_str, s) in blocked_slots)
                else "BOOKED"
                if (d_str, s) in booked_map
                else "AVAILABLE"
            )
            if not is_unavail:
                available_count += 1
            day_slots.append({"slot": s, "status": status_val, "available": not is_unavail})

        days.append(
            {
                "date": d_str,
                "is_past": is_past,
                "fully_booked": not is_past and available_count == 0,
                "available_slots_count": available_count,
                "slots": day_slots,
            }
        )

    return {
        "month": month,
        "time_slots": DEFAULT_TIME_SLOTS,
        "days": days,
    }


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
