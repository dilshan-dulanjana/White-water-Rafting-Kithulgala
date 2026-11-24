"""Admin reports summary router – monthly confirmed, paid, unpaid, and 6-month trend."""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.core.deps import BOOKING_ROLES, require_roles
from app.modules.bookings.models import Booking, BookingStatus, PaymentStatus
from app.modules.customers.models import Customer
from app.modules.packages.models import Package
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["admin-reports"])


@router.get("/summary")
async def get_reports_summary(
    month: str = Query(default="", description="YYYY-MM for monthly breakdown"),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> dict[str, Any]:
    now = datetime.now(UTC)
    today = date.today()
    thirty_days_ago = now - timedelta(days=30)

    if month and len(month) == 7 and "-" in month:
        y_str, m_str = month.split("-")
        sel_year, sel_mon = int(y_str), int(m_str)
    else:
        sel_year, sel_mon = today.year, today.month
        month = f"{sel_year:04d}-{sel_mon:02d}"

    _, last_day = calendar.monthrange(sel_year, sel_mon)
    month_start = date(sel_year, sel_mon, 1)
    month_end = date(sel_year, sel_mon, last_day)

    bookings = await Booking.find_all().to_list()
    pkgs = await Package.find_all().to_list()
    pkg_titles = {str(p.id): p.title for p in pkgs}

    by_status: dict[str, int] = defaultdict(int)
    rev_by_month: dict[str, int] = defaultdict(int)
    total_revenue = 0
    paid_revenue_total = 0
    bookings_today = 0

    # Selected month metrics
    month_confirmed = 0
    month_pending = 0
    month_paid = 0
    month_unpaid_confirmed = 0
    month_paid_revenue = 0

    for b in bookings:
        by_status[b.status.value] += 1
        if b.date == today:
            bookings_today += 1

        amt = int(b.paid_amount or b.price_snapshot.get("total", 0))
        if b.status in (BookingStatus.CONFIRMED, BookingStatus.COMPLETED):
            total_revenue += amt
            month_key = b.date.strftime("%Y-%m")
            rev_by_month[month_key] += amt
        if b.payment_status == PaymentStatus.PAID:
            paid_revenue_total += amt

        if month_start <= b.date <= month_end:
            if b.status == BookingStatus.PENDING_APPROVAL:
                month_pending += 1
            if b.status in (BookingStatus.CONFIRMED, BookingStatus.COMPLETED):
                month_confirmed += 1
                if b.payment_status == PaymentStatus.PAID:
                    month_paid += 1
                    month_paid_revenue += amt
                else:
                    month_unpaid_confirmed += 1

    # Last 6 months chronologically
    months: list[dict[str, Any]] = []
    year, mon = today.year, today.month
    keys: list[str] = []
    for _ in range(6):
        keys.append(f"{year:04d}-{mon:02d}")
        mon -= 1
        if mon == 0:
            mon = 12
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
            "package_title": pkg_titles.get(b.package_id, "")
            or ", ".join(a.get("name", "") for a in b.activities),
            "date": b.date.isoformat(),
            "slot": b.slot,
            "guests": b.guests,
            "contact": b.contact,
            "price_snapshot": b.price_snapshot,
            "status": b.status.value,
            "payment_status": b.payment_status.value,
            "created_at": b.created_at.isoformat(),
        }
        for b in upcoming_docs
    ]

    return {
        "month": month,
        "month_confirmed_bookings": month_confirmed,
        "month_pending_bookings": month_pending,
        "month_paid_bookings": month_paid,
        "month_unpaid_confirmed": month_unpaid_confirmed,
        "month_paid_revenue": month_paid_revenue,
        "total_bookings": len(bookings),
        "pending_bookings": by_status.get(BookingStatus.PENDING_APPROVAL.value, 0),
        "confirmed_bookings": by_status.get(BookingStatus.CONFIRMED.value, 0),
        "paid_bookings": sum(1 for b in bookings if b.payment_status == PaymentStatus.PAID),
        "bookings_today": bookings_today,
        "total_revenue": total_revenue,
        "paid_revenue_total": paid_revenue_total,
        "currency": "LKR",
        "new_customers_30d": new_customers_30d,
        "bookings_by_status": dict(by_status),
        "revenue_by_month": months,
        "upcoming": upcoming,
    }
