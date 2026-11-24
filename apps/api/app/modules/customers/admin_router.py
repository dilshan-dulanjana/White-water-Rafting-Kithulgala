"""Admin customers router – view registered customers, bookings count, and total spent."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.core.deps import BOOKING_ROLES, require_roles
from app.modules.customers.models import Customer
from app.modules.users.models import User

router = APIRouter(prefix="/customers", tags=["admin-customers"])


@router.get("")
async def admin_list_customers(
    q: str | None = Query(default=None),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> list[dict[str, Any]]:
    customers = await Customer.find_all().sort("-created_at").to_list()
    if q:
        needle = q.strip().lower()
        customers = [
            c
            for c in customers
            if needle in c.name.lower()
            or needle in str(c.email).lower()
            or needle in (c.phone or c.whatsapp or "").lower()
        ]
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "email": str(c.email),
            "phone": c.phone or c.whatsapp or "",
            "country": c.country,
            "is_local": c.is_local,
            "bookings_count": c.bookings_count,
            "total_spent": c.total_spent,
            "created_at": c.created_at.isoformat(),
        }
        for c in customers
    ]
