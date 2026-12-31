"""Builds emails from auto-escaped templates (a customer's name can never inject HTML)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.adapters.ports import EmailMessage
from app.core.config import settings
from app.modules.bookings.models import Booking
from app.modules.settings.models import SiteSettings

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent.parent / "templates" / "email"),
    autoescape=True,
    undefined=StrictUndefined,
)

BookingEmail = Literal["received", "confirmed", "rejected", "cancelled", "reminder"]
_COPY: dict[BookingEmail, tuple[str, str]] = {
    "received": (
        "We have your request",
        "We will call or WhatsApp you to confirm it. You pay nothing until you arrive.",
    ),
    "confirmed": (
        "Your trip is confirmed",
        "Your place is reserved. Bring dry clothes and a towel, and pay when you arrive.",
    ),
    "rejected": (
        "We could not confirm your trip",
        "Sorry, we cannot run this trip. You can pick another time online.",
    ),
    "cancelled": ("Your trip is cancelled", "This booking has been cancelled."),
    "reminder": ("See you tomorrow", "Your trip is tomorrow. Bring dry clothes and a towel."),
}


def _money(b: Booking) -> str:
    return f"{b.price_snapshot.get('currency', 'LKR')} {b.price_snapshot.get('total', 0) / 100:,.2f}"


def booking_email(b: Booking, kind: BookingEmail, site: SiteSettings) -> EmailMessage:
    heading, message = _COPY[kind]
    total = _money(b)
    html = _env.get_template("booking.html").render(
        b=b, heading=heading, message=message, total=total, site=site, site_url=settings.SITE_URL
    )
    text = (
        f"{heading}\n\n{message}\n\nReference: {b.reference}\nWhen: {b.date:%d %B %Y}, {b.slot}\n"
        f"To pay on arrival: {total}\n\n{settings.SITE_URL}/account"
    )
    return EmailMessage(to=b.contact["email"], subject=f"{heading} ({b.reference})", html=html, text=text)


def admin_alert_email(b: Booking, site: SiteSettings) -> EmailMessage | None:
    to = settings.ADMIN_ALERT_EMAIL or site.email
    if not to:
        return None
    html = _env.get_template("admin_alert.html").render(b=b, total=_money(b), site=site)
    text = f"New booking request {b.reference}\n{b.contact.get('phone', '')}\n{b.date} at {b.slot}"
    return EmailMessage(to=to, subject=f"New booking request {b.reference}", html=html, text=text)


def reset_email(to: str, name: str, token: str, site: SiteSettings) -> EmailMessage:
    # In the #fragment, the token never reaches server logs or a Referer header.
    url = f"{settings.SITE_URL}/reset-password#token={token}"
    html = _env.get_template("reset.html").render(name=name, url=url, site=site)
    text = f"Set a new password within 30 minutes:\n{url}\n\nIf you did not ask for this, ignore this email."
    return EmailMessage(to=to, subject="Set a new password", html=html, text=text)
