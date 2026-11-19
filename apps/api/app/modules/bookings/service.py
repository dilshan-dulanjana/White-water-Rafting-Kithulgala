"""
Booking service – all booking business logic lives here.
Routers are thin; they call these functions.
"""
from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Optional

from beanie.operators import Inc, Set

from app.core.config import settings
from app.core.errors import AppError, ConflictError, NotFoundError, UnprocessableError
from app.core.security import generate_otp, hash_otp, verify_otp
from app.modules.bookings.models import Booking, BookingStatus, EmailVerification, PaymentStatus
from app.modules.bookings.schemas import BookingCreateIn, BookingPriceSnapshot
from app.modules.packages.models import Package, SlotInventory
from app.modules.customers.models import Customer
from app.modules.events.models import Event, PromoCode
from app.modules.audit.service import log_action
from app.worker.tasks import (
    send_otp_email_task,
    send_booking_confirmation_task,
    send_admin_booking_alert_task,
)

logger = logging.getLogger(__name__)

_BOOKING_REF_PREFIX = "KR"


def _generate_reference() -> str:
    year = datetime.now(UTC).year
    token = secrets.token_hex(3).upper()  # 6 hex chars
    return f"{_BOOKING_REF_PREFIX}-{year}-{token}"


async def _compute_price(
    package: Package,
    guests: dict,
    event: Optional[Event],
    promo: Optional[PromoCode],
    date: "datetime.date",
) -> BookingPriceSnapshot:
    """
    Server-side price calculation. NEVER trust the client's price.
    Returns a full snapshot with line items, discount, and total.
    """
    adults: int = guests.get("adults", 0)
    children: int = guests.get("children", 0)
    currency = "LKR"  # TODO: derive from customer's country when FX is wired up
    audience = "FOREIGN"  # TODO: detect LOCAL vs FOREIGN from contact info

    def _find_price(age_group: str) -> int:
        for tier in package.pricing:
            if tier.get("audience") == audience and tier.get("age_group") == age_group:
                return int(tier.get("amount", 0))
        return 0

    adult_rate = _find_price("ADULT")
    child_rate = _find_price("CHILD")

    lines = []
    if adults:
        lines.append({"label": f"{adults} Adult(s)", "unit": adult_rate, "qty": adults, "total": adult_rate * adults})
    if children:
        lines.append({"label": f"{children} Child(ren)", "unit": child_rate, "qty": children, "total": child_rate * children})

    subtotal = sum(l["total"] for l in lines)
    discount = 0

    # Apply event discount
    if event and str(package.id) in event.package_ids:
        if event.discount_type == "PERCENT":
            discount = int(subtotal * event.discount_value / 100)
        else:
            discount = int(event.discount_value)

    # Apply promo code (overrides or stacks – here we take the greater)
    if promo:
        if promo.type == "PERCENT":
            promo_discount = int(subtotal * promo.value / 100)
        else:
            promo_discount = int(promo.value)
        discount = max(discount, promo_discount)

    total = max(subtotal - discount, 0)

    return BookingPriceSnapshot(
        lines=lines,
        subtotal=subtotal,
        discount=discount,
        total=total,
        currency=currency,
    )


async def _hold_slot(package_id: str, date: "datetime.date", slot: str, n: int) -> None:
    """
    Atomically increment `held` by n only if capacity is not exceeded.
    Uses a MongoDB conditional update (findOneAndUpdate equivalent).
    Raises ConflictError if no capacity.
    """
    result = await SlotInventory.find_one(
        SlotInventory.package_id == package_id,
        SlotInventory.date == date,
        SlotInventory.slot == slot,
    )
    if result is None:
        raise NotFoundError("Slot not found for this package and date")

    if result.booked + result.held + n > result.capacity:
        raise ConflictError("Not enough capacity for this slot")

    # Atomic conditional increment using Motor's raw update
    collection = SlotInventory.get_motor_collection()
    update_result = await collection.find_one_and_update(
        {
            "_id": result.id,
            "$expr": {"$lte": [{"$add": ["$booked", "$held", n]}, "$capacity"]},
        },
        {"$inc": {"held": n}, "$set": {"updated_at": datetime.now(UTC)}},
    )
    if update_result is None:
        # Race condition: another request took the last slot
        raise ConflictError("Slot just sold out – please choose another time")


async def _release_slot(package_id: str, date: "datetime.date", slot: str, n: int) -> None:
    """Decrement held by n (never go below 0)."""
    collection = SlotInventory.get_motor_collection()
    await collection.update_one(
        {"package_id": package_id, "date": date, "slot": slot, "held": {"$gte": n}},
        {"$inc": {"held": -n}, "$set": {"updated_at": datetime.now(UTC)}},
    )


async def _convert_held_to_booked(package_id: str, date: "datetime.date", slot: str, n: int) -> None:
    """On confirmation, move n from held -> booked."""
    collection = SlotInventory.get_motor_collection()
    await collection.update_one(
        {"package_id": package_id, "date": date, "slot": slot},
        {"$inc": {"held": -n, "booked": n}, "$set": {"updated_at": datetime.now(UTC)}},
    )


async def create_booking(payload: BookingCreateIn, client_ip: str) -> Booking:
    """
    POST /bookings implementation.
    1. Validate package and slot exist
    2. Recompute price server-side
    3. Hold the slot atomically
    4. Create Booking document
    5. Send OTP email
    """
    # 1. Load package
    package = await Package.find_one(Package.slug == payload.package_slug, Package.status == "PUBLISHED")
    if package is None:
        raise NotFoundError("Package not found")

    if payload.slot not in package.slots:
        raise UnprocessableError(f"Slot '{payload.slot}' is not valid for this package")

    # 2. Load optional event / promo
    event: Optional[Event] = None
    if payload.event_id:
        event = await Event.get(payload.event_id)

    promo: Optional[PromoCode] = None
    if payload.promo_code:
        promo = await PromoCode.find_one(PromoCode.code == payload.promo_code.upper())
        if promo is None or promo.status != "ACTIVE":
            raise UnprocessableError("Invalid or expired promo code")
        if promo.max_uses and promo.used >= promo.max_uses:
            raise UnprocessableError("Promo code has reached its usage limit")

    # 3. Compute price
    total_guests = payload.guests.get("adults", 0) + payload.guests.get("children", 0)
    if total_guests < 1:
        raise UnprocessableError("At least one guest is required")

    price = await _compute_price(package, payload.guests, event, promo, payload.date)

    # 4. Hold slot
    await _hold_slot(str(package.id), payload.date, payload.slot, total_guests)

    # 5. Upsert customer
    customer = await Customer.find_one(Customer.email == payload.contact["email"])
    if customer is None:
        customer = Customer(
            name=payload.contact["name"],
            email=payload.contact["email"],
            whatsapp=payload.contact.get("phone"),
            country=payload.contact.get("country", ""),
        )
        await customer.insert()

    # 6. Create booking
    hold_expires = datetime.now(UTC) + timedelta(minutes=settings.slot_hold_minutes if hasattr(settings, "slot_hold_minutes") else 15)
    booking = Booking(
        reference=_generate_reference(),
        package_id=str(package.id),
        customer_id=str(customer.id),
        event_id=str(event.id) if event else None,
        promo_code=payload.promo_code,
        date=payload.date,
        slot=payload.slot,
        guests=payload.guests,
        contact=payload.contact,
        price_snapshot=price.model_dump(),
        status=BookingStatus.EMAIL_PENDING,
        hold_expires_at=hold_expires,
        source=payload.source or {},
    )
    await booking.insert()

    # 7. Create OTP verification record
    otp = generate_otp()
    otp_hash = hash_otp(otp)
    verification = EmailVerification(
        booking_id=str(booking.id),
        email=payload.contact["email"],
        otp_hash=otp_hash,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    await verification.insert()

    # 8. Queue OTP email (async via Celery)
    send_otp_email_task.delay(
        email=payload.contact["email"],
        name=payload.contact["name"],
        otp=otp,
        booking_ref=booking.reference,
    )

    await log_action(
        action="booking.created",
        resource_type="booking",
        resource_id=str(booking.id),
        ip=client_ip,
    )

    return booking


async def verify_booking_email(booking_id: str, otp: str) -> Booking:
    """
    POST /bookings/{id}/verify-email
    Verify the OTP, transition booking state, convert hold to booked on CONFIRMED.
    """
    booking = await Booking.get(booking_id)
    if booking is None:
        raise NotFoundError("Booking not found")

    if booking.status not in (BookingStatus.EMAIL_PENDING,):
        raise UnprocessableError(f"Booking is already in state '{booking.status}'")

    if booking.hold_expires_at and datetime.now(UTC) > booking.hold_expires_at:
        await _expire_booking(booking)
        raise UnprocessableError("Booking hold has expired. Please start again.")

    verification = await EmailVerification.find_one(
        EmailVerification.booking_id == booking_id,
        EmailVerification.used_at == None,  # noqa: E711
    )
    if verification is None:
        raise NotFoundError("No pending verification found for this booking")

    if verification.expires_at < datetime.now(UTC):
        raise UnprocessableError("OTP has expired. Request a new one.")

    if verification.attempts >= 5:
        raise UnprocessableError("Too many incorrect attempts. Please resend a new OTP.")

    # Constant-time compare
    if not verify_otp(otp, verification.otp_hash):
        await verification.update(Inc({EmailVerification.attempts: 1}))
        raise UnprocessableError("Incorrect OTP")

    # Mark OTP used
    await verification.update(Set({EmailVerification.used_at: datetime.now(UTC)}))

    # Determine next booking state
    # TODO: read auto_approve_after_verify from SiteSettings singleton
    next_status = BookingStatus.CONFIRMED  # simplified; pull from settings in production
    total_guests = booking.guests.get("adults", 0) + booking.guests.get("children", 0)

    updates: dict = {
        Booking.email_verified: True,
        Booking.verified_at: datetime.now(UTC),
        Booking.status: next_status,
        Booking.updated_at: datetime.now(UTC),
    }
    await booking.update(Set(updates))

    if next_status == BookingStatus.CONFIRMED:
        await _convert_held_to_booked(booking.package_id, booking.date, booking.slot, total_guests)
        # Queue confirmation emails
        send_booking_confirmation_task.delay(booking_id=str(booking.id))
        send_admin_booking_alert_task.delay(booking_id=str(booking.id))

    await log_action(action="booking.verified", resource_type="booking", resource_id=str(booking.id))

    # Reload to return fresh state
    return await Booking.get(booking_id)  # type: ignore[return-value]


async def resend_otp(booking_id: str) -> None:
    """POST /bookings/{id}/resend-otp"""
    booking = await Booking.get(booking_id)
    if booking is None:
        raise NotFoundError("Booking not found")
    if booking.status != BookingStatus.EMAIL_PENDING:
        raise UnprocessableError("Cannot resend OTP for this booking")

    verification = await EmailVerification.find_one(
        EmailVerification.booking_id == booking_id,
        EmailVerification.used_at == None,  # noqa: E711
    )
    if verification is None:
        raise NotFoundError("No active verification found")

    now = datetime.now(UTC)
    # Rate limit: max 3 resends, cooldown 60s
    if verification.resend_count >= 3:
        raise AppError("Maximum resend limit reached")
    if verification.last_resend_at and (now - verification.last_resend_at).seconds < 60:
        raise AppError("Please wait 60 seconds before requesting another OTP")

    otp = generate_otp()
    otp_hash = hash_otp(otp)
    await verification.update(Set({
        EmailVerification.otp_hash: otp_hash,
        EmailVerification.expires_at: now + timedelta(minutes=10),
        EmailVerification.attempts: 0,
        EmailVerification.last_resend_at: now,
        EmailVerification.resend_count: verification.resend_count + 1,
    }))

    send_otp_email_task.delay(
        email=booking.contact["email"],
        name=booking.contact["name"],
        otp=otp,
        booking_ref=booking.reference,
    )


async def _expire_booking(booking: Booking) -> None:
    """Mark a booking EXPIRED and release its slot hold."""
    total_guests = booking.guests.get("adults", 0) + booking.guests.get("children", 0)
    await booking.update(Set({Booking.status: BookingStatus.EXPIRED, Booking.updated_at: datetime.now(UTC)}))
    await _release_slot(booking.package_id, booking.date, booking.slot, total_guests)
    await log_action(action="booking.expired", resource_type="booking", resource_id=str(booking.id))


async def get_booking_by_ref(reference: str) -> Booking:
    booking = await Booking.find_one(Booking.reference == reference)
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking

