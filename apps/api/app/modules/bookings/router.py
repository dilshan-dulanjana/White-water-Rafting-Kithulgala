"""
Public booking router – includes authenticated multi-activity checkout + legacy booking endpoints.
"""
from __future__ import annotations

import secrets
from datetime import UTC, date, datetime
from typing import Any, Literal

from beanie import PydanticObjectId
from fastapi import Response, APIRouter, Depends, Request, status
from pydantic import BaseModel, Field

from app.core.errors import AppError, ConflictError
from app.core.rate_limit import rate_limit
from app.modules.activities.models import Activity
from app.modules.availability.models import BlockedSlot
from app.modules.bookings import service
from app.modules.bookings.models import Booking, BookingStatus, PaymentStatus
from app.modules.bookings.schemas import BookingCreateIn, BookingOut, BookingVerifyIn
from app.modules.customers.auth_router import get_current_customer
from app.modules.customers.models import Customer
from app.modules.packages.models import Package

router = APIRouter(prefix="/bookings", tags=["bookings"])

_booking_limiter = rate_limit("15 per 10 minute")
_otp_limiter = rate_limit("5 per minute")


class CheckoutBookingIn(BaseModel):
    date: date
    slot: str = Field(min_length=4, max_length=10)
    audience: Literal["LOCAL", "FOREIGN"] = "LOCAL"
    adults: int = Field(ge=1, le=50, default=1)
    children: int = Field(ge=0, le=50, default=0)
    activity_ids: list[str] = Field(default_factory=list)
    package_id: str | None = None
    promo_code: str | None = None
    phone: str | None = None
    notes: str = Field(default="", max_length=500)


@router.post("/checkout", status_code=status.HTTP_201_CREATED)
async def checkout_booking(
    payload: CheckoutBookingIn,
    customer: Customer = Depends(get_current_customer),
    _: None = Depends(_booking_limiter),
) -> dict[str, Any]:
    """Authenticated customer checkout: select multiple activities (and/or a package) + date & time.
    Always starts in PENDING_APPROVAL so Admin verifies with the customer before confirming & blocking the calendar.
    """
    if not payload.activity_ids and not payload.package_id:
        raise AppError("Please select at least one activity or package")

    if payload.date < date.today():
        raise AppError("Booking date cannot be in the past")

    # Reject if that specific date+slot is already CONFIRMED or admin-blocked
    blocked = await BlockedSlot.find_one(
        BlockedSlot.date == payload.date,
        {"slot": {"$in": ["ALL", payload.slot]}},
    )
    if blocked:
        raise ConflictError("Selected date/time slot is closed by admin. Please choose another time.")

    existing_confirmed = await Booking.find_one(
        Booking.date == payload.date,
        Booking.slot == payload.slot,
        {"status": {"$in": [BookingStatus.CONFIRMED.value, BookingStatus.COMPLETED.value]}},
    )
    if existing_confirmed:
        raise ConflictError("This time slot is already booked. Please choose another time slot.")

    total_guests = payload.adults + payload.children
    currency = "LKR" if payload.audience == "LOCAL" else "USD"
    lines: list[dict[str, Any]] = []
    activity_snapshots: list[dict[str, Any]] = []
    subtotal = 0

    # Server-side pricing for every selected activity
    for aid in payload.activity_ids:
        if not PydanticObjectId.is_valid(aid):
            continue
        act = await Activity.get(PydanticObjectId(aid))
        if act is None or not act.is_active:
            continue
        unit_price = act.price_local if payload.audience == "LOCAL" else act.price_foreign
        line_total = unit_price * total_guests
        subtotal += line_total
        activity_snapshots.append(
            {
                "activity_id": str(act.id),
                "name": act.name,
                "unit_price": unit_price,
                "currency": currency,
                "quantity": total_guests,
                "subtotal": line_total,
            }
        )
        lines.append(
            {
                "label": f"{act.name} × {total_guests} guest(s)",
                "amount": line_total,
            }
        )

    # Optional bundled package
    pkg_id_str = ""
    if payload.package_id and PydanticObjectId.is_valid(payload.package_id):
        pkg = await Package.get(PydanticObjectId(payload.package_id))
        if pkg:
            pkg_id_str = str(pkg.id)
            tier = next(
                (t for t in pkg.pricing if t.get("audience") == payload.audience and t.get("age_group") == "ADULT"),
                None,
            )
            unit = int(tier.get("amount", 0)) if tier else 0
            line_total = unit * total_guests
            subtotal += line_total
            lines.append({"label": f"{pkg.title} × {total_guests} guest(s)", "amount": line_total})

    if not lines:
        raise AppError("Selected activities or package could not be found")

    ref = f"KR-{datetime.now(UTC).year}-{secrets.randbelow(900000) + 100000}"
    phone_val = payload.phone or customer.phone or customer.whatsapp or ""

    booking = Booking(
        reference=ref,
        package_id=pkg_id_str,
        activities=activity_snapshots,
        customer_id=str(customer.id),
        promo_code=payload.promo_code,
        date=payload.date,
        slot=payload.slot,
        guests={
            "adults": payload.adults,
            "children": payload.children,
            "audience": payload.audience,
        },
        contact={
            "name": customer.name,
            "email": str(customer.email),
            "phone": phone_val,
        },
        notes=payload.notes,
        price_snapshot={
            "lines": lines,
            "subtotal": subtotal,
            "discount": 0,
            "total": subtotal,
            "currency": currency,
        },
        status=BookingStatus.PENDING_APPROVAL,
        email_verified=True,
        payment_status=PaymentStatus.UNPAID,
        payment_method="ON_SITE",
    )
    await booking.insert()

    customer.bookings_count += 1
    if phone_val and not customer.phone:
        customer.phone = phone_val
    customer.updated_at = datetime.now(UTC)
    await customer.save()

    return {
        "id": str(booking.id),
        "reference": booking.reference,
        "date": booking.date.isoformat(),
        "slot": booking.slot,
        "activities": booking.activities,
        "guests": booking.guests,
        "contact": booking.contact,
        "price_snapshot": booking.price_snapshot,
        "status": booking.status.value,
        "payment_status": booking.payment_status.value,
        "created_at": booking.created_at.isoformat(),
    }


@router.post("", status_code=status.HTTP_201_CREATED, response_model=BookingOut)
async def create_booking(
    payload: BookingCreateIn,
    request: Request,
    _: None = Depends(_booking_limiter),
) -> BookingOut:
    booking = await service.create_booking(payload, client_ip=request.client.host if request.client else "")
    return _to_out(booking)


@router.post("/{booking_id}/verify-email", response_model=BookingOut)
async def verify_email(
    booking_id: str,
    payload: BookingVerifyIn,
    _: None = Depends(_otp_limiter),
) -> BookingOut:
    booking = await service.verify_booking_email(booking_id, payload.otp)
    return _to_out(booking)


@router.post("/{booking_id}/resend-otp", status_code=status.HTTP_204_NO_CONTENT, response_class=Response, response_model=None)
async def resend_otp(
    booking_id: str,
    _: None = Depends(_otp_limiter),
) -> None:
    await service.resend_otp(booking_id)


@router.get("/{reference}", response_model=BookingOut)
async def get_booking(reference: str) -> BookingOut:
    booking = await service.get_booking_by_ref(reference)
    return _to_out(booking)


def _to_out(booking: object) -> BookingOut:
    return BookingOut(
        id=str(booking.id),  # type: ignore[attr-defined]
        reference=booking.reference,  # type: ignore[attr-defined]
        package_id=booking.package_id,  # type: ignore[attr-defined]
        date=booking.date,  # type: ignore[attr-defined]
        slot=booking.slot,  # type: ignore[attr-defined]
        guests=booking.guests,  # type: ignore[attr-defined]
        contact={k: v for k, v in booking.contact.items() if k != "phone"},  # type: ignore[attr-defined]
        price_snapshot=booking.price_snapshot,  # type: ignore[attr-defined]
        status=booking.status,  # type: ignore[attr-defined]
        email_verified=booking.email_verified,  # type: ignore[attr-defined]
        payment_status=booking.payment_status,  # type: ignore[attr-defined]
        created_at=booking.created_at.isoformat(),  # type: ignore[attr-defined]
    )
