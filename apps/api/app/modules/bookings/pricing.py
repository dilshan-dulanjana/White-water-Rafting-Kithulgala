"""The single place where a booking price is calculated (quote and checkout both use it)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from beanie import PydanticObjectId
from beanie.operators import In

from app.core.errors import NotFoundError, UnprocessableError
from app.modules.activities.models import Activity
from app.modules.bookings.schemas import QuoteIn
from app.modules.events.models import DiscountType, Event, EventStatus
from app.modules.packages.models import Package, PackageStatus
from app.modules.settings.models import SiteSettings


@dataclass
class Quote:
    currency: str
    lines: list[dict[str, Any]] = field(default_factory=list)
    activities: list[dict[str, Any]] = field(default_factory=list)
    package: Package | None = None
    event: Event | None = None
    discount: int = 0

    @property
    def subtotal(self) -> int:
        return sum(line["amount"] for line in self.lines)

    def snapshot(self) -> dict[str, Any]:
        return {
            "lines": self.lines,
            "subtotal": self.subtotal,
            "discount": self.discount,
            "total": self.subtotal - self.discount,
            "currency": self.currency,
        }


def _tier(package: Package, audience: str, age_group: str) -> int | None:
    for tier in package.pricing:
        if tier.get("audience") == audience and tier.get("age_group") == age_group:
            return int(tier["amount"])
    return None


def usd_to_lkr_rate(site: SiteSettings) -> float:
    return float(site.fx_rates.get("USD") or 300)


async def _find_event(code: str, data: QuoteIn) -> Event:
    event = await Event.find_one(Event.promo_code == code, Event.status == EventStatus.ACTIVE)
    if event is None:
        raise UnprocessableError("This promo code is not valid")
    if not event.start_date <= data.date <= event.end_date:
        raise UnprocessableError(
            f"This code is for trips between {event.start_date:%d %b %Y} and {event.end_date:%d %b %Y}"
        )
    if event.package_ids and data.package_id not in event.package_ids:
        raise UnprocessableError("This code is only for selected packages")
    return event


async def build_quote(data: QuoteIn, site: SiteSettings) -> Quote:
    local = data.audience == "LOCAL"
    guests = data.adults + data.children
    quote = Quote(currency="LKR" if local else "USD")

    if data.activity_ids:
        found = {
            str(a.id): a
            for a in await Activity.find(
                In(Activity.id, [PydanticObjectId(i) for i in data.activity_ids]),
                Activity.is_active == True,  # noqa: E712
            ).to_list()
        }
        for activity_id in data.activity_ids:
            activity = found.get(activity_id)
            if activity is None:
                # Never drop an item silently: the customer would pay for less than they chose.
                raise NotFoundError("One of your activities is no longer available")
            unit = activity.price_local if local else activity.price_foreign
            quote.lines.append({"label": activity.name, "unit": unit, "qty": guests, "amount": unit * guests})
            quote.activities.append(
                {
                    "activity_id": activity_id,
                    "name": activity.name,
                    "unit_price": unit,
                    "currency": quote.currency,
                    "quantity": guests,
                    "subtotal": unit * guests,
                }
            )

    package_total = 0
    if data.package_id:
        package = await Package.get(PydanticObjectId(data.package_id))
        if package is None or package.status != PackageStatus.PUBLISHED:
            raise NotFoundError("This package is no longer available")
        adult = _tier(package, data.audience, "ADULT")
        if adult is None:
            raise UnprocessableError("This package has no price for your group. Contact us to book it.")
        child = _tier(package, data.audience, "CHILD")
        rows = [
            (f"{package.title}, adults", adult, data.adults),
            (f"{package.title}, children", adult if child is None else child, data.children),
        ]
        for label, unit, qty in rows:
            if qty:
                quote.lines.append({"label": label, "unit": unit, "qty": qty, "amount": unit * qty})
                package_total += unit * qty
        quote.package = package

    if data.promo_code:
        event = await _find_event(data.promo_code, data)
        # A code limited to packages discounts the package, not the extra activities.
        base = package_total if event.package_ids else quote.subtotal
        if event.discount_type == DiscountType.PERCENT:
            discount = round(base * event.discount_value / 100)
        else:  # FIXED values are whole rupees
            lkr_minor = event.discount_value * 100
            discount = round(lkr_minor if local else lkr_minor / usd_to_lkr_rate(site))
        quote.discount = max(0, min(discount, base))
        quote.event = event
    return quote
