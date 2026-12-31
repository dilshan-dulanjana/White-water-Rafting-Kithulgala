from __future__ import annotations

from typing import Any

from app.modules.bookings.models import Booking


def customer_booking(b: Booking) -> dict[str, Any]:
    """What a customer may see of their own booking (no internal payment notes)."""
    return {
        "id": str(b.id),
        "reference": b.reference,
        "date": b.date.isoformat(),
        "slot": b.slot,
        "activities": b.activities,
        "package_id": b.package_id,
        "package_title": b.package_title,
        "guests": b.guests,
        "contact": b.contact,
        "promo_code": b.promo_code,
        "price_snapshot": b.price_snapshot,
        "status": b.status.value,
        "status_reason": b.status_reason,
        "payment_status": b.payment_status.value,
        "notes": b.notes,
        "reviewed": b.review_id is not None,
        "created_at": b.created_at.isoformat(),
    }


def admin_booking(b: Booking, package_titles: dict[str, str] | None = None) -> dict[str, Any]:
    title = b.package_title or (package_titles or {}).get(b.package_id, "")
    names = [title] if title else []
    names += [str(a.get("name", "")) for a in b.activities]
    return {
        **customer_booking(b),
        "package_title": " + ".join(names),
        "payment_method": b.payment_method,
        "paid_amount": b.paid_amount,
        "paid_at": b.paid_at.isoformat() if b.paid_at else None,
        "paid_by": b.paid_by,
        "payment_notes": b.payment_notes,
    }
