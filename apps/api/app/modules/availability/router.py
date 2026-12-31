"""Public booking calendar. Only confirmed bookings and closed slots take a departure away;
pending requests do not, because staff may still reject them."""

from __future__ import annotations

import calendar
import datetime as dt
from collections import Counter
from typing import Any

from beanie.operators import In
from fastapi import APIRouter, Query

from app.core.time import local_today, trip_start, utcnow
from app.core.validators import MonthKey
from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import OCCUPYING, Booking
from app.modules.bookings.service import MAX_DAYS_AHEAD
from app.modules.settings.service import get_site_settings

router = APIRouter(prefix="/availability", tags=["availability"])


@router.get("/calendar")
async def booking_calendar(month: MonthKey | None = Query(default=None)) -> dict[str, Any]:
    site = await get_site_settings()
    today = local_today()
    first = dt.date.fromisoformat(f"{month}-01") if month else today.replace(day=1)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])

    taken = Counter(
        (b.date, b.slot)
        for b in await Booking.find(
            Booking.date >= first, Booking.date <= last, In(Booking.status, list(OCCUPYING))
        ).to_list()
    )
    closed = {
        (b.date, b.slot) for b in await BlockedSlot.find(BlockedSlot.date >= first, BlockedSlot.date <= last).to_list()
    }
    earliest = utcnow() + dt.timedelta(hours=site.min_notice_hours)
    horizon = today + dt.timedelta(days=MAX_DAYS_AHEAD)

    days: list[dict[str, Any]] = []
    for number in range(1, last.day + 1):
        day = first.replace(day=number)
        slots = []
        for slot in site.time_slots:
            if day > horizon or trip_start(day, slot) < earliest:
                state = "PAST"
            elif (day, "ALL") in closed or (day, slot) in closed:
                state = "BLOCKED"
            elif taken[(day, slot)] >= site.groups_per_slot:
                state = "BOOKED"
            else:
                state = "AVAILABLE"
            slots.append({"slot": slot, "status": state, "available": state == "AVAILABLE"})
        free = sum(s["status"] == "AVAILABLE" for s in slots)
        is_past = all(s["status"] == "PAST" for s in slots)
        days.append(
            {
                "date": day.isoformat(),
                "is_past": is_past,
                "fully_booked": not is_past and free == 0,
                "available_slots_count": free,
                "slots": slots,
            }
        )
    return {"month": f"{first:%Y-%m}", "time_slots": site.time_slots, "days": days}
