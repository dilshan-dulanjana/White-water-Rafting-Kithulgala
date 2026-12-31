"""Customer list for staff, and removing a customer who asks for it."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import BOOKING_ROLES, get_or_404, require_roles
from app.modules.customers import service
from app.modules.customers.models import Customer
from app.modules.users.models import User, UserRole

router = APIRouter(prefix="/customers", tags=["admin-customers"])


@router.get("")
async def list_customers(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(require_roles(*BOOKING_ROLES)),
) -> list[dict[str, Any]]:
    filters: list[Any] = []
    if q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        filters.append({"$or": [{f: pattern} for f in ("name", "email", "phone")]})
    customers = await Customer.find(*filters).sort("-created_at").limit(limit).to_list()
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


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(customer_id: str, user: User = Depends(require_roles(UserRole.SUPER_ADMIN))) -> None:
    await service.delete_customer(await get_or_404(Customer, customer_id, "Customer"), user)
