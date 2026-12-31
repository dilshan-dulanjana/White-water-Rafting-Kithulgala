"""Booking input. Prices never appear here: the server computes them."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.core.validators import SlotTime

ObjectIdStr = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{24}$")]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ()-]{7,25}$")]


class QuoteIn(BaseModel):
    date: dt.date
    audience: Literal["LOCAL", "FOREIGN"]
    adults: int = Field(ge=1, le=50)
    children: int = Field(default=0, ge=0, le=50)
    activity_ids: list[ObjectIdStr] = Field(default_factory=list, max_length=20)
    package_id: ObjectIdStr | None = None
    promo_code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=30)] | None = None

    @model_validator(mode="after")
    def _something_selected(self) -> Self:
        if not self.activity_ids and not self.package_id:
            raise ValueError("Choose at least one activity or package")
        self.activity_ids = list(dict.fromkeys(self.activity_ids))  # a repeated id is charged once
        return self


class CheckoutIn(QuoteIn):
    slot: SlotTime
    phone: Phone | None = None
    notes: str = Field(default="", max_length=500)


class ReasonIn(BaseModel):
    reason: str = Field(default="", max_length=300)


class MarkPaidIn(BaseModel):
    payment_method: Literal["ON_SITE_CASH", "ON_SITE_CARD", "BANK_TRANSFER"] = "ON_SITE_CASH"
    paid_amount: int | None = Field(default=None, ge=0)  # minor units; defaults to the booking total
    payment_notes: str = Field(default="", max_length=300)
    mark_completed: bool = True
