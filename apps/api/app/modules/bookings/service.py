"""Booking lifecycle. Routers call these functions and hold no business rules."""

from __future__ import annotations

import datetime as dt
import secrets
from typing import Any

from beanie import PydanticObjectId
from beanie.operators import In
from pymongo.errors import DuplicateKeyError

from app.core.deps import get_or_404
from app.core.errors import ConflictError, UnprocessableError
from app.core.time import local_today, trip_start, utcnow
from app.modules.audit.service import log_action
from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import (
    OCCUPYING,
    TRANSITIONS,
    Booking,
    BookingStatus,
    PaymentStatus,
    SlotReservation,
)
from app.modules.bookings.pricing import build_quote, usd_to_lkr_rate
from app.modules.bookings.schemas import CheckoutIn, MarkPaidIn
from app.modules.customers.models import Customer
from app.modules.settings.models import SiteSettings
from app.modules.settings.service import get_site_settings
from app.modules.users.models import User
from app.worker import tasks
from app.worker.queue import enqueue

MAX_DAYS_AHEAD = 365
# No 0/O/1/I: references get read out over the phone.
_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def new_reference() -> str:
    return f"KR-{local_today():%y}-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))


# ── Availability ──────────────────────────────────────────────────────────────
async def ensure_slot_open(day: dt.date, slot: str, site: SiteSettings) -> None:
    if slot not in site.time_slots:
        raise UnprocessableError("Choose one of the listed departure times")
    if day > local_today() + dt.timedelta(days=MAX_DAYS_AHEAD):
        raise UnprocessableError("Bookings open one year ahead")
    if trip_start(day, slot) < utcnow() + dt.timedelta(hours=site.min_notice_hours):
        raise UnprocessableError("This departure is too soon to book online. Choose a later time.")
    if await BlockedSlot.find_one(BlockedSlot.date == day, In(BlockedSlot.slot, ["ALL", slot])):
        raise ConflictError("We are closed at that time. Choose another time.")
    if await _confirmed_count(day, slot) >= site.groups_per_slot:
        raise ConflictError("That time has just been taken. Choose another time.")


async def _confirmed_count(day: dt.date, slot: str) -> int:
    return await Booking.find(Booking.date == day, Booking.slot == slot, In(Booking.status, list(OCCUPYING))).count()


async def _reserve_seat(booking: Booking, site: SiteSettings) -> None:
    full = ConflictError("Another booking is already confirmed for that time")
    # The count also covers bookings confirmed before reservations existed.
    if await _confirmed_count(booking.date, booking.slot) >= site.groups_per_slot:
        raise full
    for seat in range(site.groups_per_slot):
        try:
            await SlotReservation(date=booking.date, slot=booking.slot, seat=seat, booking_id=str(booking.id)).insert()
            return
        except DuplicateKeyError as exc:
            if "one_seat_per_booking" in str(exc):
                return  # a retried confirm already holds its seat
    raise full


async def _release_seat(booking: Booking) -> None:
    await SlotReservation.find(SlotReservation.booking_id == str(booking.id)).delete()


# ── Checkout ──────────────────────────────────────────────────────────────────
async def checkout(data: CheckoutIn, customer: Customer) -> Booking:
    site = await get_site_settings()
    await ensure_slot_open(data.date, data.slot, site)
    phone = data.phone or customer.phone
    if not phone:
        raise UnprocessableError("Add a phone number so we can confirm your booking")

    duplicate = await Booking.find_one(
        Booking.customer_id == str(customer.id),
        Booking.date == data.date,
        Booking.slot == data.slot,
        In(Booking.status, [BookingStatus.PENDING_APPROVAL, BookingStatus.CONFIRMED]),
    )
    if duplicate:  # double tap, or a retry after a dropped connection
        raise ConflictError(f"You already have a booking for this time ({duplicate.reference})")

    quote = await build_quote(data, site)
    booking = Booking(
        reference=new_reference(),
        package_id=str(quote.package.id) if quote.package else "",
        package_title=quote.package.title if quote.package else "",
        activities=quote.activities,
        customer_id=str(customer.id),
        event_id=str(quote.event.id) if quote.event else None,
        promo_code=data.promo_code if quote.event else None,
        date=data.date,
        slot=data.slot,
        guests={"adults": data.adults, "children": data.children, "audience": data.audience},
        contact={"name": customer.name, "email": str(customer.email), "phone": phone},
        notes=data.notes,
        price_snapshot=quote.snapshot(),
    )
    await booking.insert()
    await Customer.get_pymongo_collection().update_one(
        {"_id": customer.id},
        {"$inc": {"bookings_count": 1}, "$set": {"updated_at": utcnow(), "phone": phone}},
    )
    await log_action("CREATE_BOOKING", "booking", str(booking.id), str(customer.id), "customer")
    await enqueue(tasks.send_booking_email, str(booking.id), "received")
    await enqueue(tasks.send_admin_alert, str(booking.id))
    return booking


# ── Lifecycle ─────────────────────────────────────────────────────────────────
async def _reload(booking: Booking) -> Booking:
    return await get_or_404(Booking, str(booking.id), "Booking")


async def _move(booking: Booking, to: BookingStatus, **fields: Any) -> Booking:
    """Atomic transition: succeeds only if the status is still the one we read."""
    if to not in TRANSITIONS.get(booking.status, frozenset()):
        label = booking.status.value.replace("_", " ").lower()
        raise ConflictError(f"This booking is {label} and cannot be changed that way")
    result = await Booking.get_pymongo_collection().update_one(
        {"_id": booking.id, "status": booking.status.value},
        {"$set": {"status": to.value, "updated_at": utcnow(), **fields}},
    )
    if result.modified_count == 0:
        raise ConflictError("Someone else just changed this booking. Refresh and try again.")
    return await _reload(booking)


async def confirm(booking: Booking, actor: User) -> Booking:
    if BookingStatus.CONFIRMED not in TRANSITIONS.get(booking.status, frozenset()):
        return await _move(booking, BookingStatus.CONFIRMED)  # raises the right message
    await _reserve_seat(booking, await get_site_settings())
    try:
        booking = await _move(booking, BookingStatus.CONFIRMED)
    except ConflictError:
        current = await Booking.get(booking.id)
        if current is None or current.status not in OCCUPYING:  # keep a parallel confirm's seat
            await _release_seat(booking)
        raise
    await log_action("CONFIRM_BOOKING", "booking", str(booking.id), str(actor.id), "admin")
    await enqueue(tasks.send_booking_email, str(booking.id), "confirmed")
    return booking


async def reject(booking: Booking, actor: User, reason: str) -> Booking:
    booking = await _move(booking, BookingStatus.REJECTED, status_reason=reason)
    await log_action("REJECT_BOOKING", "booking", str(booking.id), str(actor.id), "admin", metadata={"reason": reason})
    await enqueue(tasks.send_booking_email, str(booking.id), "rejected")
    return booking


async def cancel(booking: Booking, actor_id: str, actor_type: str, reason: str) -> Booking:
    booking = await _move(booking, BookingStatus.CANCELLED, status_reason=reason)
    await _release_seat(booking)
    await log_action("CANCEL_BOOKING", "booking", str(booking.id), actor_id, actor_type, metadata={"reason": reason})
    await enqueue(tasks.send_booking_email, str(booking.id), "cancelled")
    return booking


async def cancel_by_customer(booking: Booking, customer: Customer) -> Booking:
    site = await get_site_settings()
    deadline = trip_start(booking.date, booking.slot) - dt.timedelta(hours=site.cancellation_hours)
    if booking.status == BookingStatus.CONFIRMED and utcnow() > deadline:
        raise ConflictError(
            f"Confirmed trips can be cancelled online up to {site.cancellation_hours} hours before. "
            "Call us and we will help."
        )
    return await cancel(booking, str(customer.id), "customer", "Cancelled by customer")


async def finish(booking: Booking, actor: User, to: BookingStatus) -> Booking:
    booking = await _move(booking, to)
    await log_action(f"MARK_{to.value}", "booking", str(booking.id), str(actor.id), "admin")
    return booking


async def mark_paid(booking: Booking, actor: User, data: MarkPaidIn) -> Booking:
    if booking.status not in OCCUPYING:
        raise ConflictError("Confirm this booking before recording a payment")
    amount = int(booking.price_snapshot.get("total", 0)) if data.paid_amount is None else data.paid_amount
    fields: dict[str, Any] = {
        "payment_status": PaymentStatus.PAID.value,
        "payment_method": data.payment_method,
        "paid_amount": amount,
        "paid_at": utcnow(),
        "paid_by": str(actor.email),
        "payment_notes": data.payment_notes,
        "updated_at": utcnow(),
    }
    if data.mark_completed:
        fields["status"] = BookingStatus.COMPLETED.value
    # Filter on "not yet paid", so a double tap cannot record the money twice.
    result = await Booking.get_pymongo_collection().update_one(
        {"_id": booking.id, "status": booking.status.value, "payment_status": {"$ne": PaymentStatus.PAID.value}},
        {"$set": fields},
    )
    if result.modified_count == 0:
        raise ConflictError("This booking is already paid")

    in_lkr = amount
    if booking.price_snapshot.get("currency") == "USD":
        in_lkr = round(amount * usd_to_lkr_rate(await get_site_settings()))
    if PydanticObjectId.is_valid(booking.customer_id):
        await Customer.get_pymongo_collection().update_one(
            {"_id": PydanticObjectId(booking.customer_id)}, {"$inc": {"total_spent": in_lkr}}
        )
    await log_action(
        "MARK_PAID",
        "booking",
        str(booking.id),
        str(actor.id),
        "admin",
        metadata={"method": data.payment_method, "amount": amount},
    )
    return await _reload(booking)


async def expire_overdue() -> int:
    """Requests nobody answered before the trip day are closed automatically."""
    result = await Booking.get_pymongo_collection().update_many(
        {
            "status": BookingStatus.PENDING_APPROVAL.value,
            "date": {"$lt": dt.datetime.combine(local_today(), dt.time.min, tzinfo=dt.UTC)},
        },
        {"$set": {"status": BookingStatus.EXPIRED.value, "updated_at": utcnow()}},
    )
    return result.modified_count
