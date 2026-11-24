"""
Booking and EmailVerification Beanie Document models.
"""
from __future__ import annotations

from datetime import UTC, datetime, date
from enum import StrEnum
from typing import Optional

from beanie import Document, Indexed
from pydantic import Field


class BookingStatus(StrEnum):
    DRAFT = "DRAFT"
    EMAIL_PENDING = "EMAIL_PENDING"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    CONFIRMED = "CONFIRMED"
    COMPLETED = "COMPLETED"
    EXPIRED = "EXPIRED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"


class PaymentStatus(StrEnum):
    UNPAID = "UNPAID"
    PARTIAL = "PARTIAL"
    PAID = "PAID"
    REFUNDED = "REFUNDED"


class Booking(Document):
    reference: Indexed(str, unique=True)  # type: ignore[valid-type]  # e.g. KR-2024-001234
    package_id: str = ""
    activities: list[dict] = Field(default_factory=list)  # [{activity_id, name, unit_price, currency, quantity, subtotal}]
    customer_id: str
    event_id: Optional[str] = None
    promo_code: Optional[str] = None
    date: date
    slot: str  # e.g. "08:00"
    guests: dict = Field(default_factory=dict)  # {adults: int, children: int, audience: str}
    contact: dict = Field(default_factory=dict)  # {name, email, phone}
    notes: str = ""
    # Server-computed price snapshot – never trust client prices
    price_snapshot: dict = Field(default_factory=dict)  # {lines, subtotal, discount, total, currency}
    status: BookingStatus = BookingStatus.PENDING_APPROVAL
    email_verified: bool = False
    verified_at: Optional[datetime] = None
    payment_status: PaymentStatus = PaymentStatus.UNPAID
    payment_method: str = "ON_SITE"  # ON_SITE_CASH | ON_SITE_CARD | BANK_TRANSFER | GATEWAY_PHASE2
    paid_amount: int = 0  # minor units
    paid_at: Optional[datetime] = None
    paid_by: str = ""
    payment_notes: str = ""
    source: dict = Field(default_factory=dict)  # {utm_source, utm_medium, utm_campaign}
    hold_expires_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "bookings"
        indexes = [
            [("status", 1)],
            [("date", 1)],
            [("customer_id", 1)],
        ]


class EmailVerification(Document):
    """
    Single-use OTP for email address verification.
    MongoDB TTL index on expires_at automatically deletes stale documents.
    """
    booking_id: str
    email: str
    otp_hash: str  # HMAC-SHA256(otp, OTP_PEPPER)
    expires_at: Indexed(datetime)  # type: ignore[valid-type]  # TTL 10 min
    attempts: int = 0
    last_resend_at: Optional[datetime] = None
    resend_count: int = 0
    used_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "email_verifications"

