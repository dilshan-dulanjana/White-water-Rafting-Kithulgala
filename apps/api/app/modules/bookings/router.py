"""
Public booking router – thin wrapper around the booking service.
Routers contain NO business logic.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from app.core.rate_limit import rate_limit
from app.modules.bookings import service
from app.modules.bookings.schemas import BookingCreateIn, BookingOut, BookingVerifyIn

router = APIRouter(prefix="/bookings", tags=["bookings"])

# Rate limit: 10 booking attempts per 10 minutes per IP
_booking_limiter = rate_limit("10 per 10 minute")
_otp_limiter = rate_limit("5 per minute")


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


@router.post("/{booking_id}/resend-otp", status_code=status.HTTP_204_NO_CONTENT)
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
        contact={k: v for k, v in booking.contact.items() if k != "phone"},  # don't expose phone publicly  # type: ignore[attr-defined]
        price_snapshot=booking.price_snapshot,  # type: ignore[attr-defined]
        status=booking.status,  # type: ignore[attr-defined]
        email_verified=booking.email_verified,  # type: ignore[attr-defined]
        payment_status=booking.payment_status,  # type: ignore[attr-defined]
        created_at=booking.created_at.isoformat(),  # type: ignore[attr-defined]
    )

