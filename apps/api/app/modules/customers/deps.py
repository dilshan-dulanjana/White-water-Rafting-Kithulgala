from __future__ import annotations

from fastapi import Header

from app.core.deps import bearer_subject
from app.core.errors import UnauthorizedError
from app.modules.customers.models import Customer


async def get_current_customer(authorization: str | None = Header(default=None)) -> Customer:
    customer = await Customer.get(bearer_subject(authorization, "customer"))
    if customer is None:
        raise UnauthorizedError("Sign in to continue")
    return customer
