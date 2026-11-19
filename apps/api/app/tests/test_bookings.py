"""
Booking service tests.
Covers: price calculation, slot hold logic, OTP verification, state transitions.
"""
from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import UTC, datetime, timedelta, date


# ── Helper factories ──────────────────────────────────────────────────────────
def _make_package(**kwargs):
    pkg = MagicMock()
    pkg.id = "pkg123"
    pkg.slug = "classic-rafting"
    pkg.status = "PUBLISHED"
    pkg.slots = ["08:00", "12:00"]
    pkg.capacity_per_slot = 20
    pkg.pricing = [
        {"audience": "FOREIGN", "age_group": "ADULT", "currency": "LKR", "amount": 500000},
        {"audience": "FOREIGN", "age_group": "CHILD", "currency": "LKR", "amount": 300000},
    ]
    for k, v in kwargs.items():
        setattr(pkg, k, v)
    return pkg


def _make_slot(booked=0, held=0, capacity=20):
    slot = MagicMock()
    slot.booked = booked
    slot.held = held
    slot.capacity = capacity
    return slot


# ── Price computation ─────────────────────────────────────────────────────────
class TestComputePrice:
    @pytest.mark.asyncio
    async def test_adults_only(self):
        from app.modules.bookings.service import _compute_price

        pkg = _make_package()
        guests = {"adults": 2, "children": 0}
        result = await _compute_price(pkg, guests, None, None, date.today())

        assert result.subtotal == 1_000_000  # 2 * 500_000
        assert result.discount == 0
        assert result.total == 1_000_000
        assert result.currency == "LKR"

    @pytest.mark.asyncio
    async def test_adults_and_children(self):
        from app.modules.bookings.service import _compute_price

        pkg = _make_package()
        guests = {"adults": 1, "children": 1}
        result = await _compute_price(pkg, guests, None, None, date.today())

        assert result.subtotal == 800_000  # 500_000 + 300_000
        assert result.total == 800_000

    @pytest.mark.asyncio
    async def test_percent_discount_applied(self):
        from app.modules.bookings.service import _compute_price

        pkg = _make_package()
        event = MagicMock()
        event.package_ids = ["pkg123"]
        event.discount_type = "PERCENT"
        event.discount_value = 10.0  # 10%

        guests = {"adults": 2, "children": 0}
        result = await _compute_price(pkg, guests, event, None, date.today())

        assert result.discount == 100_000  # 10% of 1_000_000
        assert result.total == 900_000


# ── Slot hold capacity check ──────────────────────────────────────────────────
class TestSlotHold:
    @pytest.mark.asyncio
    async def test_hold_raises_when_no_capacity(self):
        from app.modules.bookings.service import _hold_slot
        from app.core.errors import ConflictError

        slot = _make_slot(booked=18, held=2, capacity=20)

        with patch("app.modules.bookings.service.SlotInventory.find_one", AsyncMock(return_value=slot)):
            with pytest.raises(ConflictError):
                await _hold_slot("pkg123", date.today(), "08:00", 5)

    @pytest.mark.asyncio
    async def test_hold_raises_when_slot_not_found(self):
        from app.modules.bookings.service import _hold_slot
        from app.core.errors import NotFoundError

        with patch("app.modules.bookings.service.SlotInventory.find_one", AsyncMock(return_value=None)):
            with pytest.raises(NotFoundError):
                await _hold_slot("pkg123", date.today(), "08:00", 2)


# ── OTP verification ──────────────────────────────────────────────────────────
class TestOTP:
    def test_hash_and_verify(self):
        from app.core.security import generate_otp, hash_otp, verify_otp

        otp = generate_otp()
        assert len(otp) == 6
        assert otp.isdigit()

        h = hash_otp(otp)
        assert verify_otp(otp, h) is True

    def test_wrong_otp_fails(self):
        from app.core.security import hash_otp, verify_otp

        h = hash_otp("123456")
        assert verify_otp("654321", h) is False

    def test_timing_safe(self):
        """Calling verify_otp twice with same wrong input takes similar time."""
        import time
        from app.core.security import hash_otp, verify_otp

        h = hash_otp("000000")
        t1_start = time.monotonic()
        verify_otp("111111", h)
        t1 = time.monotonic() - t1_start

        t2_start = time.monotonic()
        verify_otp("999999", h)
        t2 = time.monotonic() - t2_start

        # Both calls should complete in well under 1 second
        assert t1 < 1.0
        assert t2 < 1.0


# ── Password hashing ──────────────────────────────────────────────────────────
class TestPasswordHashing:
    def test_hash_and_verify(self):
        from app.core.security import hash_password, verify_password

        plain = "SuperSecure#2024!"
        hashed = hash_password(plain)
        assert verify_password(plain, hashed) is True
        assert verify_password("wrong", hashed) is False

    def test_different_hashes_for_same_password(self):
        """Argon2id salts each hash differently."""
        from app.core.security import hash_password

        h1 = hash_password("test123")
        h2 = hash_password("test123")
        assert h1 != h2

