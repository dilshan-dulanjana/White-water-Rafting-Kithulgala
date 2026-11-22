"""Admin reports summary router."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends

from app.core.deps import BOOKING_ROLES, require_roles
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.customers.models import Customer
from app.modules.packages.models import Package
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["admin-reports"])


@router.get("/summary")
async def get_reports_summary(
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    now = datetime.now(UTC)
    today = date.today()
    thirty_days_ago = now - timedelta(days=30)

    bookings = await Booking.find_all().to_list()
    pkgs = await Package.find_all().to_list()
    pkg_titles = {str(p.id): p.title for p in pkgs}

    by_status: dict[str, int] = defaultdict(int)
    rev_by_month: dict[str, int] = defaultdict(int)
    total_revenue = 0
    bookings_today = 0

    for b in bookings:
        by_status[b.status.value] += 1
        if b.date == today:
            bookings_today += 1
        if b.status in (BookingStatus.CONFIRMED, BookingStatus.COMPLETED):
            amt = int(b.price_snapshot.get("total", 0))
            total_revenue += amt
            month_key = b.created_at.strftime("%Y-%m")
            rev_by_month[month_key] += amt

    # Last 6 months ordered chronologically
    months: list[dict[str, Any]] = []
    year, month = today.year, today.month
    keys: list[str] = []
    for _ in range(6):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    for k in reversed(keys):
        months.append({"month": k, "amount": rev_by_month.get(k, 0)})

    new_customers_30d = await Customer.find(Customer.created_at >= thirty_days_ago).count()

    upcoming_docs = sorted(
        [b for b in bookings if b.status == BookingStatus.CONFIRMED and b.date >= today],
        key=lambda x: (x.date, x.slot),
    )[:5]

    upcoming = [
        {
            "id": str(b.id),
            "reference": b.reference,
            "package_id": b.package_id,
            "package_title": pkg_titles.get(b.package_id, ""),
            "date": b.date.isoformat(),
            "slot": b.slot,
            "guests": b.guests,
            "contact": b.contact,
            "price_snapshot": b.price_snapshot,
            "status": b.status.value,
            "email_verified": b.email_verified,
            "payment_status": b.payment_status.value,
            "created_at": b.created_at.isoformat(),
        }
        for b in upcoming_docs
    ]

    return {
        "total_bookings": len(bookings),
        "pending_bookings": by_status.get(BookingStatus.PENDING_APPROVAL.value, 0),
        "confirmed_bookings": by_status.get(BookingStatus.CONFIRMED.value, 0),
        "bookings_today": bookings_today,
        "total_revenue": total_revenue,
        "currency": "LKR",
        "new_customers_30d": new_customers_30d,
        "bookings_by_status": dict(by_status),
        "revenue_by_month": months,
        "upcoming": upcoming,
    }
