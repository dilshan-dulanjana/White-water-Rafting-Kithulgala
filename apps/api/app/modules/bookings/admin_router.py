"""Staff view of bookings: search, month calendar and lifecycle actions."""

from __future__ import annotations

import calendar
import datetime as dt
import re
from collections import defaultdict
from typing import Any

from beanie import PydanticObjectId
from beanie.operators import In
from fastapi import APIRouter, Depends, Query

from app.core.deps import BOOKING_ROLES, get_or_404, require_roles
from app.core.time import local_today
from app.core.validators import MonthKey
from app.modules.availability.models import BlockedSlot
from app.modules.bookings import service
from app.modules.bookings.models import Booking, BookingStatus, PaymentStatus
from app.modules.bookings.schemas import MarkPaidIn, ReasonIn
from app.modules.bookings.serializers import admin_booking
from app.modules.packages.models import Package
from app.modules.users.models import User

router = APIRouter(prefix="/bookings", tags=["admin-bookings"])
staff = require_roles(*BOOKING_ROLES)


async def _serialize(bookings: list[Booking]) -> list[dict[str, Any]]:
    missing = {b.package_id for b in bookings if b.package_id and not b.package_title}
    ids = [PydanticObjectId(i) for i in missing if PydanticObjectId.is_valid(i)]
    titles = {str(p.id): p.title for p in await Package.find(In(Package.id, ids)).to_list()} if ids else {}
    return [admin_booking(b, titles) for b in bookings]


@router.get("/calendar")
async def month_calendar(month: MonthKey | None = Query(default=None), user: User = Depends(staff)) -> dict[str, Any]:
    first = dt.date.fromisoformat(f"{month}-01") if month else local_today().replace(day=1)
    days = calendar.monthrange(first.year, first.month)[1]
    last = first.replace(day=days)
    bookings = await Booking.find(Booking.date >= first, Booking.date <= last).sort("+date", "+slot").to_list()
    blocked = await BlockedSlot.find(BlockedSlot.date >= first, BlockedSlot.date <= last).to_list()

    by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in await _serialize(bookings):
        by_date[item["date"]].append(item)
    blocked_by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for b in blocked:
        blocked_by_date[b.date.isoformat()].append({"id": str(b.id), "slot": b.slot, "reason": b.reason})
    return {
        "month": f"{first:%Y-%m}",
        "days_in_month": days,
        "bookings_by_date": by_date,
        "blocked_by_date": blocked_by_date,
    }


@router.get("")
async def list_bookings(
    status: BookingStatus | None = None,
    payment_status: PaymentStatus | None = None,
    q: str = Query(default="", max_length=100),
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    user: User = Depends(staff),
) -> dict[str, Any]:
    filters: list[Any] = []
    if status:
        filters.append(Booking.status == status)
    if payment_status:
        filters.append(Booking.payment_status == payment_status)
    if date_from:
        filters.append(Booking.date >= date_from)
    if date_to:
        filters.append(Booking.date <= date_to)
    if q.strip():
        # Escaped: user text is matched literally, never run as a pattern.
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        filters.append({"$or": [{f: pattern} for f in ("reference", "contact.name", "contact.email", "contact.phone")]})
    query = Booking.find(*filters)
    total = await query.count()
    items = await query.sort("-created_at").skip((page - 1) * page_size).limit(page_size).to_list()
    return {"items": await _serialize(items), "total": total, "page": page, "page_size": page_size}


async def _load(booking_id: str) -> Booking:
    return await get_or_404(Booking, booking_id, "Booking")


async def _one(booking: Booking) -> dict[str, Any]:
    return (await _serialize([booking]))[0]


@router.get("/{booking_id}")
async def get_booking(booking_id: str, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await _load(booking_id))


@router.post("/{booking_id}/confirm")
async def confirm(booking_id: str, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await service.confirm(await _load(booking_id), user))


@router.post("/{booking_id}/reject")
async def reject(booking_id: str, payload: ReasonIn, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await service.reject(await _load(booking_id), user, payload.reason))


@router.post("/{booking_id}/cancel")
async def cancel(booking_id: str, payload: ReasonIn, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await service.cancel(await _load(booking_id), str(user.id), "admin", payload.reason))


@router.post("/{booking_id}/mark-paid")
async def mark_paid(booking_id: str, payload: MarkPaidIn, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await service.mark_paid(await _load(booking_id), user, payload))


@router.post("/{booking_id}/complete")
async def complete(booking_id: str, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await service.finish(await _load(booking_id), user, BookingStatus.COMPLETED))


@router.post("/{booking_id}/no-show")
async def no_show(booking_id: str, user: User = Depends(staff)) -> dict[str, Any]:
    return await _one(await service.finish(await _load(booking_id), user, BookingStatus.NO_SHOW))
