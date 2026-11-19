"""
Pydantic v2 schemas for the bookings module.
Input validation lives here; models.py defines the DB shape.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


_MONGO_OP_RE = re.compile(r"\$")


def _no_mongo_operators(v: str) -> str:
    """Reject any value that contains Mongo operator characters."""
    if _MONGO_OP_RE.search(v):
        raise ValueError("Invalid characters in input")
    return v


class GuestsIn(BaseModel):
    adults: int = Field(ge=0, le=50)
    children: int = Field(ge=0, le=50)


class ContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=80)

    @field_validator("name", "phone", "country", mode="before")
    @classmethod
    def _strip_operators(cls, v: object) -> object:
        if isinstance(v, str):
            return _no_mongo_operators(v)
        return v


class BookingCreateIn(BaseModel):
    package_slug: str = Field(min_length=1, max_length=120)
    date: date
    slot: str = Field(min_length=4, max_length=10)  # e.g. "08:00"
    guests: dict = Field(default_factory=dict)
    contact: dict = Field(default_factory=dict)
    event_id: Optional[str] = None
    promo_code: Optional[str] = Field(default=None, max_length=30)
    source: Optional[dict] = None  # UTM params
    captcha_token: str = Field(min_length=1)  # Cloudflare Turnstile token

    @field_validator("package_slug", "slot", mode="before")
    @classmethod
    def _strip_operators(cls, v: object) -> object:
        if isinstance(v, str):
            return _no_mongo_operators(v)
        return v


class BookingVerifyIn(BaseModel):
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class BookingPriceSnapshot(BaseModel):
    lines: list[dict]
    subtotal: int
    discount: int
    total: int
    currency: str


class BookingOut(BaseModel):
    id: str
    reference: str
    package_id: str
    date: date
    slot: str
    guests: dict
    contact: dict
    price_snapshot: dict
    status: str
    email_verified: bool
    payment_status: str
    created_at: str

    model_config = {"from_attributes": True}

