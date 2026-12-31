"""Customer accounts: sign-up, sign-in, password reset, profile and own bookings."""

from __future__ import annotations

import datetime as dt
from typing import Any

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.deps import get_or_404
from app.core.errors import ConflictError, NotFoundError, UnauthorizedError, UnprocessableError
from app.core.rate_limit import enforce, rate_limit
from app.core.security import create_token, generate_token, hash_password, hash_token, verify_password
from app.core.time import utcnow
from app.modules.audit.service import log_action
from app.modules.auth import lockout, sessions
from app.modules.bookings import service as bookings
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.bookings.schemas import Phone
from app.modules.bookings.serializers import customer_booking
from app.modules.content.models import Review
from app.modules.customers.deps import get_current_customer
from app.modules.customers.models import Customer, PasswordReset
from app.worker import tasks
from app.worker.queue import enqueue

router = APIRouter(prefix="/customer-auth", tags=["customer"], dependencies=[Depends(sessions.verify_origin)])
RESET_VALID_FOR = dt.timedelta(minutes=30)


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Phone
    password: str = Field(min_length=8, max_length=128)
    country: str = Field(default="", max_length=80)
    is_local: bool = False


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: Phone | None = None
    country: str | None = Field(default=None, max_length=80)
    is_local: bool | None = None


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=10, max_length=1000)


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


def _token_out(c: Customer) -> dict[str, Any]:
    return {
        "access_token": create_token(str(c.id), "customer"),
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
        "customer": _customer_out(c),
    }


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("customer-register", "10 per 10 minutes"))],
)
async def register(payload: RegisterIn, request: Request, response: Response) -> dict[str, Any]:
    email = str(payload.email).lower()
    # Includes old records without a password: claiming one must go through the reset email,
    # otherwise anyone could read that person's bookings by registering their address.
    taken = ConflictError("This email already has an account. Sign in, or reset your password.")
    if await Customer.find_one(Customer.email == email):
        raise taken
    customer = Customer(
        **payload.model_dump(exclude={"password", "email"}),
        email=email,
        password_hash=await hash_password(payload.password),
    )
    try:
        await customer.insert()
    except DuplicateKeyError as exc:
        raise taken from exc
    await sessions.start(request, response, "customer", str(customer.id))
    return _token_out(customer)


@router.post("/login", dependencies=[Depends(rate_limit("customer-login", "15 per minute"))])
async def login(payload: LoginIn, request: Request, response: Response) -> dict[str, Any]:
    customer = await Customer.find_one(Customer.email == str(payload.email).lower())
    lockout.ensure_not_locked(customer)
    stored = customer.password_hash if customer else None
    if not await verify_password(payload.password, stored) or customer is None:
        if customer:
            await lockout.record_failure(customer)
        raise UnauthorizedError("Wrong email or password")
    await lockout.record_success(customer)
    await sessions.start(request, response, "customer", str(customer.id))
    return _token_out(customer)


@router.post("/refresh", dependencies=[Depends(rate_limit("customer-refresh", "60 per minute"))])
async def refresh(request: Request, response: Response) -> dict[str, Any]:
    customer = await Customer.get(PydanticObjectId(await sessions.rotate(request, response, "customer")))
    if customer is None:
        raise UnauthorizedError("Sign in again")
    return _token_out(customer)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response) -> None:
    await sessions.end(request, response, "customer")


@router.post(
    "/forgot-password",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("forgot", "5 per 10 minutes"))],
)
async def forgot_password(payload: ForgotIn) -> dict[str, str]:
    email = str(payload.email).lower()
    await enforce("forgot-email", "3 per hour", email)
    customer = await Customer.find_one(Customer.email == email)
    if customer:
        raw = generate_token(32)
        await PasswordReset.find(PasswordReset.customer_id == str(customer.id)).delete()
        await PasswordReset(
            customer_id=str(customer.id), token_hash=hash_token(raw), expires_at=utcnow() + RESET_VALID_FOR
        ).insert()
        await enqueue(tasks.send_password_reset, email, customer.name, raw)
    # Same answer either way: does not reveal who has an account.
    return {"detail": "If that email has an account, a reset link is on its way."}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset", "10 per 10 minutes"))])
async def reset_password(payload: ResetIn, request: Request, response: Response) -> dict[str, Any]:
    # Delete-and-return makes the link single use even under parallel requests.
    doc = await PasswordReset.get_pymongo_collection().find_one_and_delete({"token_hash": hash_token(payload.token)})
    invalid = UnprocessableError("This reset link has expired. Request a new one.")
    if doc is None or doc["expires_at"] < utcnow():
        raise invalid
    customer = await Customer.get(PydanticObjectId(doc["customer_id"]))
    if customer is None:
        raise invalid
    customer.password_hash = await hash_password(payload.password)
    customer.failed_logins, customer.locked_until = 0, None
    customer.updated_at = utcnow()
    await customer.save()
    await sessions.revoke_all("customer", str(customer.id))
    await log_action("RESET_PASSWORD", "customer", str(customer.id), str(customer.id), "customer")
    await sessions.start(request, response, "customer", str(customer.id))
    return _token_out(customer)


@router.get("/me")
async def me(customer: Customer = Depends(get_current_customer)) -> dict[str, Any]:
    return _customer_out(customer)


@router.patch("/me")
async def update_me(payload: ProfileIn, customer: Customer = Depends(get_current_customer)) -> dict[str, Any]:
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    await customer.set({**changes, "updated_at": utcnow()})
    return _customer_out(customer)


# ── Own bookings ──────────────────────────────────────────────────────────────
async def _own_booking(booking_id: str, customer: Customer) -> Booking:
    booking = await get_or_404(Booking, booking_id, "Booking")
    if booking.customer_id != str(customer.id):
        raise NotFoundError("Booking not found")  # 404, not 403: do not confirm it exists
    return booking


@router.get("/bookings")
async def my_bookings(customer: Customer = Depends(get_current_customer)) -> list[dict[str, Any]]:
    query = Booking.find(Booking.customer_id == str(customer.id)).sort("-created_at").limit(100)
    return [customer_booking(b) for b in await query.to_list()]


@router.get("/bookings/{booking_id}")
async def my_booking(booking_id: str, customer: Customer = Depends(get_current_customer)) -> dict[str, Any]:
    return customer_booking(await _own_booking(booking_id, customer))


@router.post("/bookings/{booking_id}/cancel")
async def cancel_my_booking(booking_id: str, customer: Customer = Depends(get_current_customer)) -> dict[str, Any]:
    booking = await _own_booking(booking_id, customer)
    return customer_booking(await bookings.cancel_by_customer(booking, customer))


@router.post("/bookings/{booking_id}/review", status_code=status.HTTP_201_CREATED)
async def review_my_trip(
    booking_id: str, payload: ReviewIn, customer: Customer = Depends(get_current_customer)
) -> dict[str, Any]:
    booking = await _own_booking(booking_id, customer)
    if booking.status != BookingStatus.COMPLETED:
        raise ConflictError("You can review a trip after it is completed")
    review = Review(
        customer_name=customer.name,
        country=customer.country,
        rating=payload.rating,
        comment=payload.comment,
        package_id=booking.package_id or None,
        booking_id=str(booking.id),
        is_verified=True,
        is_featured=False,  # staff choose what appears on the site
        source="booking",
    )
    try:
        await review.insert()
    except DuplicateKeyError as exc:
        raise ConflictError("You have already reviewed this trip") from exc
    await booking.set({Booking.review_id: str(review.id)})
    return customer_booking(booking)
