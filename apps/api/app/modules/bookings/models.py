"""Bookings and the atomic slot reservations behind them."""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import Annotated, Any

from beanie import Document, Indexed
from pydantic import Field
from pymongo import IndexModel


class BookingStatus(StrEnum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    CONFIRMED = "CONFIRMED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"
    EXPIRED = "EXPIRED"
    # Only on records created by the retired guest-checkout flow:
    DRAFT = "DRAFT"
    EMAIL_PENDING = "EMAIL_PENDING"


OCCUPYING = (BookingStatus.CONFIRMED, BookingStatus.COMPLETED)

# The only legal moves. Anything else is a 409.
TRANSITIONS: dict[BookingStatus, frozenset[BookingStatus]] = {
    BookingStatus.PENDING_APPROVAL: frozenset(
        {BookingStatus.CONFIRMED, BookingStatus.REJECTED, BookingStatus.CANCELLED, BookingStatus.EXPIRED}
    ),
    BookingStatus.CONFIRMED: frozenset({BookingStatus.COMPLETED, BookingStatus.CANCELLED, BookingStatus.NO_SHOW}),
}


class PaymentStatus(StrEnum):
    UNPAID = "UNPAID"
    PARTIAL = "PARTIAL"
    PAID = "PAID"
    REFUNDED = "REFUNDED"


class Booking(Document):
    reference: Annotated[str, Indexed(unique=True)]
    package_id: str = ""
    package_title: str = ""
    activities: list[dict[str, Any]] = Field(default_factory=list)
    customer_id: str
    event_id: str | None = None
    promo_code: str | None = None
    date: dt.date
    slot: str
    guests: dict[str, Any] = Field(default_factory=dict)  # {adults, children, audience}
    contact: dict[str, Any] = Field(default_factory=dict)  # {name, email, phone}
    notes: str = ""
    price_snapshot: dict[str, Any] = Field(default_factory=dict)  # {lines, subtotal, discount, total, currency}
    status: BookingStatus = BookingStatus.PENDING_APPROVAL
    status_reason: str = ""  # shown to the customer on rejection/cancellation
    payment_status: PaymentStatus = PaymentStatus.UNPAID
    payment_method: str = "ON_SITE"
    paid_amount: int = 0
    paid_at: dt.datetime | None = None
    paid_by: str = ""
    payment_notes: str = ""
    reminder_sent_at: dt.datetime | None = None
    review_id: str | None = None
    created_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.UTC))
    updated_at: dt.datetime = Field(default_factory=lambda: dt.datetime.now(dt.UTC))

    class Settings:
        name = "bookings"
        indexes = [
            IndexModel([("status", 1), ("date", 1)], name="status_date"),
            IndexModel([("date", 1), ("slot", 1)], name="date_slot"),
            IndexModel([("customer_id", 1), ("created_at", -1)], name="customer_recent"),
        ]


class SlotReservation(Document):
    """One seat in a departure. The unique index makes double-booking impossible even when
    two admins confirm at the same instant: the second insert fails."""

    date: dt.date
    slot: str
    seat: int
    booking_id: str

    class Settings:
        name = "slot_reservations"
        indexes = [
            IndexModel([("date", 1), ("slot", 1), ("seat", 1)], name="one_group_per_seat", unique=True),
            IndexModel([("booking_id", 1)], name="one_seat_per_booking", unique=True),
        ]
