"""Customer authentication router – sign up, sign in, profile, and customer booking history."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel, EmailStr, Field

from app.core.config import settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.rate_limit import rate_limit
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.modules.bookings.models import Booking
from app.modules.customers.models import Customer

router = APIRouter(prefix="/customer-auth", tags=["customer-auth"])
_auth_limiter = rate_limit("15 per minute")


class CustomerRegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=25)
    password: str = Field(min_length=6, max_length=128)
    country: str = "Sri Lanka"
    is_local: bool = True


class CustomerLoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


def _customer_out(c: Customer) -> dict[str, Any]:
    return {
        "id": str(c.id),
        "name": c.name,
        "email": str(c.email),
        "phone": c.phone or c.whatsapp or "",
        "country": c.country,
        "is_local": c.is_local,
        "bookings_count": c.bookings_count,
    }


def _create_customer_token(c: Customer) -> str:
    # 7-day customer session token (distinct from admin tokens via type="customer")
    payload = {
        "sub": str(c.id),
        "type": "customer",
        "email": str(c.email),
        "exp": datetime.now(UTC) + timedelta(days=7),
        "iat": datetime.now(UTC),
    }
    return jwt.encode(payload, settings.JWT_ACCESS_SECRET, algorithm="HS256")


async def get_current_customer(
    authorization: str | None = Header(default=None),
) -> Customer:
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError("Please sign in to make a booking")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Session expired. Please sign in again.") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid session token") from exc

    if payload.get("type") != "customer":
        raise UnauthorizedError("Invalid customer token")
    sub = payload.get("sub")
    if not sub or not PydanticObjectId.is_valid(str(sub)):
        raise UnauthorizedError("Invalid token subject")

    customer = await Customer.get(PydanticObjectId(str(sub)))
    if customer is None:
        raise UnauthorizedError("Customer account not found")
    return customer


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_customer(
    payload: CustomerRegisterIn,
    request: Request,
    _: None = Depends(_auth_limiter),
) -> dict[str, Any]:
    email = str(payload.email).lower()
    existing = await Customer.find_one(Customer.email == email)
    if existing and existing.password_hash:
        raise ConflictError("An account with this email already exists. Please sign in.")

    pw_hash = hash_password(payload.password)
    now = datetime.now(UTC)
    if existing:
        # Upgrade a legacy guest record into a full signed-in customer account
        existing.name = payload.name
        existing.phone = payload.phone
        existing.whatsapp = payload.phone
        existing.country = payload.country
        existing.is_local = payload.is_local
        existing.password_hash = pw_hash
        existing.updated_at = now
        await existing.save()
        customer = existing
    else:
        customer = Customer(
            name=payload.name,
            email=email,
            phone=payload.phone,
            whatsapp=payload.phone,
            country=payload.country,
            is_local=payload.is_local,
            password_hash=pw_hash,
        )
        await customer.insert()

    token = _create_customer_token(customer)
    return {
        "access_token": token,
        "token_type": "bearer",
        "customer": _customer_out(customer),
    }


@router.post("/login")
async def login_customer(
    payload: CustomerLoginIn,
    request: Request,
    _: None = Depends(_auth_limiter),
) -> dict[str, Any]:
    email = str(payload.email).lower()
    customer = await Customer.find_one(Customer.email == email)
    if customer is None or not customer.password_hash:
        raise UnauthorizedError("Invalid email or password")
    if not verify_password(payload.password, customer.password_hash):
        raise UnauthorizedError("Invalid email or password")

    token = _create_customer_token(customer)
    return {
        "access_token": token,
        "token_type": "bearer",
        "customer": _customer_out(customer),
    }


@router.get("/me")
async def get_customer_me(
    customer: Customer = Depends(get_current_customer),
) -> dict[str, Any]:
    return _customer_out(customer)


@router.get("/bookings")
async def get_my_bookings(
    customer: Customer = Depends(get_current_customer),
) -> list[dict[str, Any]]:
    bookings = (
        await Booking.find(Booking.customer_id == str(customer.id))
        .sort("-created_at")
        .to_list()
    )
    return [
        {
            "id": str(b.id),
            "reference": b.reference,
            "date": b.date.isoformat(),
            "slot": b.slot,
            "activities": b.activities,
            "package_id": b.package_id,
            "guests": b.guests,
            "price_snapshot": b.price_snapshot,
            "status": b.status.value,
            "payment_status": b.payment_status.value,
            "payment_method": b.payment_method,
            "paid_amount": b.paid_amount,
            "notes": b.notes,
            "created_at": b.created_at.isoformat(),
        }
        for b in bookings
    ]
