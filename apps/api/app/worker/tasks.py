"""Background tasks. IDs travel through the queue; data is read fresh from MongoDB."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.adapters.email.factory import get_email_adapter
from app.core.time import local_today, utcnow
from app.db.init import connect, disconnect
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.settings.service import get_site_settings
from app.worker import emails
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)
_RETRY: dict[str, Any] = {
    "autoretry_for": (Exception,),
    "retry_backoff": 30,
    "retry_jitter": True,
    "max_retries": 5,
}


def _run(work: Callable[[], Awaitable[None]]) -> None:
    async def main() -> None:
        await connect(migrate=False)
        try:
            await work()
        finally:
            await disconnect()

    asyncio.run(main())


async def deliver_booking_email(booking_id: str, kind: emails.BookingEmail) -> None:
    booking = await Booking.get(booking_id)
    if booking and booking.contact.get("email"):  # empty once the customer has been deleted
        await get_email_adapter().send(emails.booking_email(booking, kind, await get_site_settings()))


async def deliver_admin_alert(booking_id: str) -> None:
    booking = await Booking.get(booking_id)
    message = emails.admin_alert_email(booking, await get_site_settings()) if booking else None
    if message:
        await get_email_adapter().send(message)


async def deliver_reset(to: str, name: str, token: str) -> None:
    await get_email_adapter().send(emails.reset_email(to, name, token, await get_site_settings()))


async def deliver_reminders() -> None:
    tomorrow = local_today() + dt.timedelta(days=1)
    due = await Booking.find(
        Booking.date == tomorrow,
        Booking.status == BookingStatus.CONFIRMED,
        Booking.reminder_sent_at == None,  # noqa: E711
    ).to_list()
    for booking in due:
        try:
            await deliver_booking_email(str(booking.id), "reminder")
            await booking.set({Booking.reminder_sent_at: utcnow()})
        except Exception:  # one bad address must not stop the others
            logger.exception("Reminder failed for %s", booking.reference)


async def expire() -> None:
    from app.modules.bookings.service import expire_overdue  # service imports this module

    count = await expire_overdue()
    if count:
        logger.info("Expired %s overdue booking requests", count)


@celery_app.task(name="send_booking_email", **_RETRY)
def send_booking_email(booking_id: str, kind: emails.BookingEmail) -> None:
    _run(lambda: deliver_booking_email(booking_id, kind))


@celery_app.task(name="send_admin_alert", **_RETRY)
def send_admin_alert(booking_id: str) -> None:
    _run(lambda: deliver_admin_alert(booking_id))


@celery_app.task(name="send_password_reset", **_RETRY)
def send_password_reset(to: str, name: str, token: str) -> None:
    _run(lambda: deliver_reset(to, name, token))


@celery_app.task(name="send_reminders")
def send_reminders() -> None:
    _run(deliver_reminders)


@celery_app.task(name="expire_overdue_bookings")
def expire_overdue_bookings() -> None:
    _run(expire)
