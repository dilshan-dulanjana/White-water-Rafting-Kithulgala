"""Admin bookings router – list, search, detail, and lifecycle transitions."""
from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.deps import BOOKING_ROLES, require_roles
from app.core.errors import ConflictError, NotFoundError
from app.modules.audit.service import log_action
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.packages.models import Package, SlotInventory
from app.modules.users.models import User

router = APIRouter(prefix="/bookings", tags=["admin-bookings"])


class ReasonIn(BaseModel):
    reason: str = ""


async def _serialize_admin_booking(b: Booking, pkg_titles: dict[str, str] | None = None) -> dict[str, Any]:
    title = ""
    if pkg_titles is not None:
        title = pkg_titles.get(b.package_id, "")
    elif PydanticObjectId.is_valid(b.package_id):
        pkg = await Package.get(PydanticObjectId(b.package_id))
        title = pkg.title if pkg else ""
    return {
        "id": str(b.id),
        "reference": b.reference,
        "package_id": b.package_id,
        "package_title": title,
        "date": b.date.isoformat(),
        "slot": b.slot,
        "guests": b.guests,
        "contact": b.contact,
        "price_snapshot": b.price_snapshot,
        "status": b.status.value,
        "email_verified": b.email_verified,
        "payment_status": b.payment_status.value,
        "created_at": b.created_at.isoformat(),
    }


async def _release_slot(b: Booking) -> None:
    headcount = int(b.guests.get("adults", 0)) + int(b.guests.get("children", 0))
    if headcount <= 0:
        return
    slot_doc = await SlotInventory.find_one(
        SlotInventory.package_id == b.package_id,
        SlotInventory.date == b.date,
        SlotInventory.slot == b.slot,
    )
    if slot_doc is None:
        return
    if b.status == BookingStatus.CONFIRMED:
        slot_doc.booked = max(0, slot_doc.booked - headcount)
    else:
        slot_doc.held = max(0, slot_doc.held - headcount)
    slot_doc.updated_at = datetime.now(UTC)
    await slot_doc.save()


@router.get("")
async def admin_list_bookings(
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    filters: list[Any] = []
    if status:
        filters.append(Booking.status == status)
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


async def _load_booking(booking_id: str) -> Booking:
    if not PydanticObjectId.is_valid(booking_id):
        raise NotFoundError("Booking not found")
    booking = await Booking.get(PydanticObjectId(booking_id))
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


@router.post("/{booking_id}/confirm")
async def admin_confirm_booking(
    booking_id: str, user: User = Depends(require_roles(*BOOKING_ROLES))
) -> dict[str, Any]:
    booking = await _load_booking(booking_id)
    if booking.status not in (BookingStatus.PENDING_APPROVAL, BookingStatus.EMAIL_PENDING):
        raise ConflictError(f"Cannot confirm booking in status {booking.status.value}")
    booking.status = BookingStatus.CONFIRMED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action("CONFIRM_BOOKING", "booking", str(booking.id), str(user.id), "admin")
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
    await _release_slot(booking)
    booking.status = BookingStatus.REJECTED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action(
        "REJECT_BOOKING",
        "booking",
        str(booking.id),
        str(user.id),
        "admin",
        metadata={"reason": payload.reason},
    )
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
    await _release_slot(booking)
    booking.status = BookingStatus.CANCELLED
    booking.updated_at = datetime.now(UTC)
    await booking.save()
    await log_action(
        "CANCEL_BOOKING",
        "booking",
        str(booking.id),
        str(user.id),
        "admin",
        metadata={"reason": payload.reason if payload else ""},
    )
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
