"""
Celery tasks for background work:
- OTP emails
- Booking confirmation emails
- Admin alerts
- Stale booking expiry (beat task)
"""
from __future__ import annotations

import asyncio
import logging

from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro: object) -> object:
    """Run an async coroutine from a sync Celery task."""
    return asyncio.get_event_loop().run_until_complete(coro)  # type: ignore[arg-type]


@celery_app.task(name="app.worker.tasks.send_otp_email", bind=True, max_retries=3)
def send_otp_email_task(self, email: str, name: str, otp: str, booking_ref: str) -> None:  # type: ignore[misc]
    """Send the OTP verification email to the customer."""
    try:
        from app.adapters.email.factory import get_email_adapter
        from app.adapters.ports import EmailMessage

        adapter = get_email_adapter()
        msg = EmailMessage(
            to=email,
            subject=f"Verify your booking {booking_ref} – Kithulgala Rafting",
            html=f"""
            <h2>Verify your email</h2>
            <p>Hi {name},</p>
            <p>Your booking reference is <strong>{booking_ref}</strong>.</p>
            <p>Your one-time verification code is:</p>
            <h1 style="letter-spacing:8px">{otp}</h1>
            <p>This code expires in 10 minutes. Do not share it with anyone.</p>
            <p>Kithulgala Rafting Adventures</p>
            """,
            text=f"Hi {name},\n\nYour OTP for booking {booking_ref} is: {otp}\n\nExpires in 10 minutes.",
        )
        _run_async(adapter.send(msg))
    except Exception as exc:
        logger.exception("OTP email failed for %s: %s", email, exc)
        raise self.retry(exc=exc, countdown=30)


@celery_app.task(name="app.worker.tasks.send_booking_confirmation", bind=True, max_retries=3)
def send_booking_confirmation_task(self, booking_id: str) -> None:  # type: ignore[misc]
    """Send booking confirmation email to customer."""
    try:
        async def _send() -> None:
            from app.modules.bookings.models import Booking
            from app.adapters.email.factory import get_email_adapter
            from app.adapters.ports import EmailMessage

            # Beanie needs to be initialised in the worker too
            from app.db.init import init_beanie_db
            await init_beanie_db()

            booking = await Booking.get(booking_id)
            if booking is None:
                logger.error("Booking %s not found for confirmation email", booking_id)
                return

            adapter = get_email_adapter()
            msg = EmailMessage(
                to=booking.contact["email"],
                subject=f"Booking Confirmed! {booking.reference} – Kithulgala Rafting",
                html=f"""
                <h2>🎉 Your booking is confirmed!</h2>
                <p>Hi {booking.contact['name']},</p>
                <p>Booking reference: <strong>{booking.reference}</strong></p>
                <p>Date: <strong>{booking.date}</strong> at <strong>{booking.slot}</strong></p>
                <p>Total: <strong>{booking.price_snapshot.get('currency')} {booking.price_snapshot.get('total', 0) / 100:.2f}</strong></p>
                <p>See you on the river! 🌊</p>
                <p>Kithulgala Rafting Adventures</p>
                """,
                text=f"Booking Confirmed!\nRef: {booking.reference}\nDate: {booking.date} at {booking.slot}",
            )
            await adapter.send(msg)

        _run_async(_send())
    except Exception as exc:
        logger.exception("Confirmation email failed for booking %s: %s", booking_id, exc)
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="app.worker.tasks.send_admin_booking_alert", bind=True, max_retries=3)
def send_admin_booking_alert_task(self, booking_id: str) -> None:  # type: ignore[misc]
    """Alert admin staff of a new confirmed booking."""
    try:
        async def _send() -> None:
            from app.modules.bookings.models import Booking
            from app.adapters.email.factory import get_email_adapter
            from app.adapters.ports import EmailMessage
            from app.core.config import settings
            from app.db.init import init_beanie_db
            await init_beanie_db()

            booking = await Booking.get(booking_id)
            if booking is None:
                return

            adapter = get_email_adapter()
            msg = EmailMessage(
                to=settings.EMAIL_FROM,
                subject=f"New Booking: {booking.reference}",
                html=f"""
                <h2>New Booking Alert</h2>
                <p>Ref: <strong>{booking.reference}</strong></p>
                <p>Customer: {booking.contact.get('name')} ({booking.contact.get('email')})</p>
                <p>Date: {booking.date} at {booking.slot}</p>
                <p>Guests: {booking.guests}</p>
                <p>Total: {booking.price_snapshot.get('currency')} {booking.price_snapshot.get('total', 0)}</p>
                """,
                text=f"New booking {booking.reference} from {booking.contact.get('email')}",
            )
            await adapter.send(msg)

        _run_async(_send())
    except Exception as exc:
        logger.exception("Admin alert failed for booking %s: %s", booking_id, exc)
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="app.worker.tasks.expire_stale_bookings")
def expire_stale_bookings() -> None:
    """
    Beat task – runs every minute.
    Finds EMAIL_PENDING bookings whose hold has expired and marks them EXPIRED.
    """
    async def _expire() -> None:
        from datetime import UTC, datetime
        from app.modules.bookings.models import Booking, BookingStatus
        from app.modules.bookings.service import _expire_booking
        from app.db.init import init_beanie_db
        await init_beanie_db()

        now = datetime.now(UTC)
        stale = await Booking.find(
            Booking.status == BookingStatus.EMAIL_PENDING,
            Booking.hold_expires_at <= now,
        ).to_list()

        for booking in stale:
            try:
                await _expire_booking(booking)
                logger.info("Expired booking %s", booking.reference)
            except Exception as exc:
                logger.error("Failed to expire booking %s: %s", booking.reference, exc)

    _run_async(_expire())

