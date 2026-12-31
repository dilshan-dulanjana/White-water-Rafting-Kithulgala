"""Dashboard numbers. MongoDB does the summing, so it stays fast as bookings grow.

LKR and USD are never added together raw: totals are in LKR with USD converted at the rate
in Site Settings, and the per-currency amounts are returned next to them.
"""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from beanie.operators import In
from fastapi import APIRouter, Depends, Query

from app.core.deps import BOOKING_ROLES, require_roles
from app.core.time import local_today, utcnow
from app.core.validators import MonthKey
from app.modules.bookings.models import OCCUPYING, Booking, BookingStatus, PaymentStatus
from app.modules.bookings.pricing import usd_to_lkr_rate
from app.modules.bookings.serializers import admin_booking
from app.modules.customers.models import Customer
from app.modules.settings.service import get_site_settings
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["admin-reports"])
TREND_MONTHS = 6


def _utc(day: dt.date) -> dt.datetime:
    return dt.datetime.combine(day, dt.time.min, tzinfo=dt.UTC)


def _months_back(first: dt.date, count: int) -> dt.date:
    index = first.year * 12 + first.month - 1 - count
    return dt.date(index // 12, index % 12 + 1, 1)


async def _paid_by_month(start: dt.date, end: dt.date) -> list[dict[str, Any]]:
    cursor = await Booking.get_pymongo_collection().aggregate(
        [
            {"$match": {"payment_status": PaymentStatus.PAID.value, "date": {"$gte": _utc(start), "$lte": _utc(end)}}},
            {
                "$group": {
                    "_id": {
                        "month": {"$dateToString": {"format": "%Y-%m", "date": "$date"}},
                        "currency": {"$ifNull": ["$price_snapshot.currency", "LKR"]},
                    },
                    "amount": {"$sum": "$paid_amount"},
                }
            },
        ]
    )
    return await cursor.to_list()


@router.get("/summary")
async def summary(
    month: MonthKey | None = Query(default=None),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    today = local_today()
    first = dt.date.fromisoformat(f"{month}-01") if month else today.replace(day=1)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    rate = usd_to_lkr_rate(await get_site_settings())

    def to_lkr(amount: int, currency: str) -> int:
        return round(amount * rate) if currency == "USD" else amount

    trend_start = _months_back(first, TREND_MONTHS - 1)
    trend = {f"{_months_back(first, i):%Y-%m}": 0 for i in reversed(range(TREND_MONTHS))}
    by_currency = {"LKR": 0, "USD": 0}
    for row in await _paid_by_month(trend_start, last):
        key, currency = row["_id"]["month"], row["_id"]["currency"]
        trend[key] += to_lkr(row["amount"], currency)
        if key == f"{first:%Y-%m}":
            by_currency[currency] = by_currency.get(currency, 0) + row["amount"]

    in_month = [Booking.date >= first, Booking.date <= last]
    occupying = In(Booking.status, list(OCCUPYING))
    upcoming = (
        await Booking.find(Booking.status == BookingStatus.CONFIRMED, Booking.date >= today)
        .sort("+date", "+slot")
        .limit(5)
        .to_list()
    )
    return {
        "month": f"{first:%Y-%m}",
        "currency": "LKR",
        "usd_rate": rate,
        "month_pending_bookings": await Booking.find(
            *in_month, Booking.status == BookingStatus.PENDING_APPROVAL
        ).count(),
        "month_confirmed_bookings": await Booking.find(*in_month, occupying).count(),
        "month_paid_bookings": await Booking.find(*in_month, Booking.payment_status == PaymentStatus.PAID).count(),
        "month_unpaid_confirmed": await Booking.find(
            *in_month, occupying, Booking.payment_status != PaymentStatus.PAID
        ).count(),
        "month_paid_revenue": sum(to_lkr(a, c) for c, a in by_currency.items()),
        "month_paid_by_currency": by_currency,
        "revenue_by_month": [{"month": k, "amount": v} for k, v in trend.items()],
        "pending_bookings": await Booking.find(Booking.status == BookingStatus.PENDING_APPROVAL).count(),
        "bookings_today": await Booking.find(Booking.date == today, occupying).count(),
        "new_customers_30d": await Customer.find(Customer.created_at >= utcnow() - dt.timedelta(days=30)).count(),
        "upcoming": [admin_booking(b) for b in upcoming],
    }
