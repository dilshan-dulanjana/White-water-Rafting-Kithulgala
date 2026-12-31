"""Price quotes (public) and checkout (signed-in customers)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status

from app.core.rate_limit import rate_limit
from app.modules.bookings import service
from app.modules.bookings.pricing import build_quote
from app.modules.bookings.schemas import CheckoutIn, QuoteIn
from app.modules.bookings.serializers import customer_booking
from app.modules.customers.deps import get_current_customer
from app.modules.customers.models import Customer
from app.modules.settings.service import get_site_settings

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("/quote", dependencies=[Depends(rate_limit("quote", "60 per minute"))])
async def quote(payload: QuoteIn) -> dict[str, Any]:
    result = await build_quote(payload, await get_site_settings())
    return {**result.snapshot(), "promo_title": result.event.title if result.event else None}


@router.post(
    "/checkout",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("checkout", "15 per 10 minutes"))],
)
async def checkout(payload: CheckoutIn, customer: Customer = Depends(get_current_customer)) -> dict[str, Any]:
    return customer_booking(await service.checkout(payload, customer))
