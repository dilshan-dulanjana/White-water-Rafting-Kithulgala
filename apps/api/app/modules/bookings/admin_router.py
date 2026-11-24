"""Admin bookings router – list, calendar view, confirm (blocks slot), manual mark-paid, and lifecycle."""
from __future__ import annotations

import calendar
from datetime import UTC, date, datetime
from typing import Any

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.deps import BOOKING_ROLES, require_roles
from app.core.errors import ConflictError, NotFoundError
from app.modules.audit.service import log_action
from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import Booking, BookingStatus, PaymentStatus
from app.modules.customers.models import Customer
from app.modules.packages.models import Package, SlotInventory
from app.modules.users.models import User

router = APIRouter(prefix="/bookings", tags=["admin-bookings"])


class ReasonIn(BaseModel):
    reason: str = ""


class MarkPaidIn(BaseModel):
    payment_method: str = "ON_SITE_CASH"  # ON_SITE_CASH | ON_SITE_CARD | BANK_TRANSFER
    paid_amount: int | None = None  # minor units; defaults to booking price_snapshot.total
    payment_notes: str = ""
    mark_completed: bool = True


async def _serialize_admin_booking(
    b: Booking, pkg_titles: dict[str, str] | None = None
) -> dict[str, Any]:
    title = ""
    if b.package_id:
        if pkg_titles is not None:
            title = pkg_titles.get(b.package_id, "")
        elif PydanticObjectId.is_valid(b.package_id):
            pkg = await Package.get(PydanticObjectId(b.package_id))
            title = pkg.title if pkg else ""
    if not title and b.activities:
        title = ", ".join(a.get("name", "") for a in b.activities)

    return {
        "id": str(b.id),
        "reference": b.reference,
        "package_id": b.package_id,
        "package_title": title,
        "activities": b.activities,
        "date": b.date.isoformat(),
        "slot": b.slot,
        "guests": b.guests,
        "contact": b.contact,
        "notes": b.notes,
        "price_snapshot": b.price_snapshot,
        "status": b.status.value,
        "email_verified": b.email_verified,
        "payment_status": b.payment_status.value,
        "payment_method": b.payment_method,
        "paid_amount": b.paid_amount,
        "paid_at": b.paid_at.isoformat() if b.paid_at else None,
        "paid_by": b.paid_by,
        "payment_notes": b.payment_notes,
        "created_at": b.created_at.isoformat(),
    }


@router.get("/calendar")
async def admin_bookings_calendar(
    month: str = Query(default="", description="YYYY-MM"),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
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

    bookings = (
        await Booking.find(Booking.date >= start_d, Booking.date <= end_d)
        .sort("+date", "+slot")
        .to_list()
    )
    blocked = await BlockedSlot.find(
        BlockedSlot.date >= start_d, BlockedSlot.date <= end_d
    ).to_list()

    pkgs = await Package.find_all().to_list()
    pkg_titles = {str(p.id): p.title for p in pkgs}

    serialized = [await _serialize_admin_booking(b, pkg_titles) for b in bookings]
    by_date: dict[str, list[dict[str, Any]]] = {}
    for item in serialized:
        by_date.setdefault(item["date"], []).append(item)

    blocked_by_date: dict[str, list[dict[str, Any]]] = {}
    for bl in blocked:
        d_str = bl.date.isoformat()
        blocked_by_date.setdefault(d_str, []).append(
            {"id": str(bl.id), "slot": bl.slot, "reason": bl.reason}
        )

    return {
        "month": month,
        "days_in_month": last_day,
        "bookings_by_date": by_date,
        "blocked_by_date": blocked_by_date,
    }


@router.get("")
async def admin_list_bookings(
    status: str | None = Query(default=None),
    payment_status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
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

    all_matching = await Booking.find(*filters).sort("-created_at").to_list()
    if q:
        needle = q.strip().lower()
        all_matching = [
            b
            for b in all_matching
            if needle in b.reference.lower()
            or needle in str(b.contact.get("name", "")).lower()
            or needle in str(b.contact.get("email", "")).lower()
            or needle in str(b.contact.get("phone", "")).lower()
        ]

    total = len(all_matching)
    start = (page - 1) * page_size
    page_items = all_matching[start : start + page_size]

    pkgs = await Package.find_all().to_list()
    pkg_titles = {str(p.id): p.title for p in pkgs}
    items = [await _serialize_admin_booking(b, pkg_titles) for b in page_items]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


async def _load_booking(booking_id: str) -> Booking:
    if not PydanticObjectId.is_valid(booking_id):
        raise NotFoundError("Booking not found")
    booking = await Booking.get(PydanticObjectId(booking_id))
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


@router.get("/{booking_id}")
async def admin_get_booking(
    booking_id: str, user: User = Depends(require_roles(*BOOKING_ROLES))
) -> dict[str, Any]:
    booking: Booking | None = None
    if PydanticObjectId.is_valid(booking_id):
        booking = await Booking.get(PydanticObjectId(booking_id))
    if booking is None:
        booking = await Booking.find_one(Booking.reference == booking_id)
    if booking is None:
        raise NotFoundError("Booking not found")
    return await _serialize_admin_booking(booking)


@router.post("/{booking_id}/confirm")
async def admin_confirm_booking(
    booking_id: str, user: User = Depends(require_roles(*BOOKING_ROLES))
) -> dict[str, Any]:
    booking = await _load_booking(booking_id)
    if booking.status not in (BookingStatus.PENDING_APPROVAL, BookingStatus.EMAIL_PENDING):
        raise ConflictError(f"Cannot confirm booking in status {booking.status.value}")

    # Prevent double-booking the same date & time slot once confirmed
    conflict = await Booking.find_one(
        Booking.date == booking.date,
        Booking.slot == booking.slot,
        {"status": {"$in": [BookingStatus.CONFIRMED.value, BookingStatus.COMPLETED.value]}},
    )
    if conflict and str(conflict.id) != str(booking.id):
        raise ConflictError(
            f"Time slot {booking.date} {booking.slot} is already confirmed for {conflict.reference}."
        )

    booking.status = BookingStatus.CONFIRMED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action("CONFIRM_BOOKING", "booking", str(booking.id), str(user.id), "admin")
    return await _serialize_admin_booking(booking)


@router.post("/{booking_id}/mark-paid")
async def admin_mark_booking_paid(
    booking_id: str,
    payload: MarkPaidIn,
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    """Manually record on-site payment when guest visits and pays. Moves booking to PAID section."""
    booking = await _load_booking(booking_id)
    if booking.status in (BookingStatus.CANCELLED, BookingStatus.REJECTED):
        raise ConflictError(f"Cannot mark {booking.status.value} booking as paid")

    now = datetime.now(UTC)
    amount = (
        payload.paid_amount
        if payload.paid_amount is not None
        else int(booking.price_snapshot.get("total", 0))
    )
    booking.payment_status = PaymentStatus.PAID
    booking.payment_method = payload.payment_method
    booking.paid_amount = amount
    booking.paid_at = now
    booking.paid_by = str(user.email)
    booking.payment_notes = payload.payment_notes
    if payload.mark_completed:
        booking.status = BookingStatus.COMPLETED
    elif booking.status == BookingStatus.PENDING_APPROVAL:
        booking.status = BookingStatus.CONFIRMED
    booking.updated_at = now
    await booking.save()

    if PydanticObjectId.is_valid(booking.customer_id):
        cust = await Customer.get(PydanticObjectId(booking.customer_id))
        if cust:
            cust.total_spent += amount
            cust.updated_at = now
            await cust.save()

    await log_action(
        "MARK_PAID",
        "booking",
        str(booking.id),
        str(user.id),
        "admin",
        metadata={"method": payload.payment_method, "amount": amount},
    )
    return await _serialize_admin_booking(booking)


@router.post("/{booking_id}/reject")
async def admin_reject_booking(
    booking_id: str,
    payload: ReasonIn,
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    booking = await _load_booking(booking_id)
    if booking.status not in (BookingStatus.PENDING_APPROVAL, BookingStatus.EMAIL_PENDING):
        raise ConflictError(f"Cannot reject booking in status {booking.status.value}")
    booking.status = BookingStatus.REJECTED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action("REJECT_BOOKING", "booking", str(booking.id), str(user.id), "admin", metadata={"reason": payload.reason})
    return await _serialize_admin_booking(booking)


@router.post("/{booking_id}/cancel")
async def admin_cancel_booking(
    booking_id: str,
    payload: ReasonIn | None = None,
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    booking = await _load_booking(booking_id)
    if booking.status in (BookingStatus.CANCELLED, BookingStatus.REJECTED, BookingStatus.COMPLETED):
        raise ConflictError(f"Cannot cancel booking in status {booking.status.value}")
    booking.status = BookingStatus.CANCELLED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action("CANCEL_BOOKING", "booking", str(booking.id), str(user.id), "admin", metadata={"reason": payload.reason if payload else ""})
    return await _serialize_admin_booking(booking)


@router.post("/{booking_id}/complete")
async def admin_complete_booking(
    booking_id: str, user: User = Depends(require_roles(*BOOKING_ROLES))
) -> dict[str, Any]:
    booking = await _load_booking(booking_id)
    if booking.status != BookingStatus.CONFIRMED:
        raise ConflictError("Only CONFIRMED bookings can be marked COMPLETED")
    booking.status = BookingStatus.COMPLETED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action("COMPLETE_BOOKING", "booking", str(booking.id), str(user.id), "admin")
    return await _serialize_admin_booking(booking)


@router.post("/{booking_id}/no-show")
async def admin_no_show_booking(
    booking_id: str, user: User = Depends(require_roles(*BOOKING_ROLES))
) -> dict[str, Any]:
    booking = await _load_booking(booking_id)
    if booking.status != BookingStatus.CONFIRMED:
        raise ConflictError("Only CONFIRMED bookings can be marked NO_SHOW")
    booking.status = BookingStatus.NO_SHOW
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action("NO_SHOW_BOOKING", "booking", str(booking.id), str(user.id), "admin")
    return await _serialize_admin_booking(booking)
