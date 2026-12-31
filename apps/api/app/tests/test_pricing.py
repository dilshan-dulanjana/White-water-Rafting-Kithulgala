import datetime as dt

import pytest

from app.modules.events.models import DiscountType, Event, EventStatus
from app.modules.packages.models import PackageStatus
from app.tests.helpers import order, trip_day


@pytest.fixture
def promo():
    async def make(**changes) -> Event:
        fields = {
            "title": "Offer",
            "slug": "offer",
            "promo_code": "RIVER10",
            "discount_value": 10,
            "start_date": dt.date.fromisoformat(trip_day(5)),
            "end_date": dt.date.fromisoformat(trip_day(15)),
        }
        event = Event(**{**fields, **changes})
        await event.insert()
        return event

    return make


async def quote(api, **changes):
    return await api.post("/bookings/quote", json=order(**changes))


async def test_activity_price_depends_on_audience(anon, activity):
    local = (await quote(anon, activity_ids=[str(activity.id)])).json()
    foreign = (await quote(anon, activity_ids=[str(activity.id)], audience="FOREIGN")).json()
    assert (local["total"], local["currency"]) == (900000, "LKR")
    assert (foreign["total"], foreign["currency"]) == (7000, "USD")


async def test_children_pay_the_child_price(anon, package):
    body = (await quote(anon, package_id=str(package.id), children=1)).json()
    assert body["total"] == 2 * 500000 + 300000


async def test_adult_price_is_used_when_no_child_price_exists(anon, package):
    body = (await quote(anon, package_id=str(package.id), children=1, audience="FOREIGN")).json()
    assert body["total"] == 3 * 4000


async def test_package_and_activity_add_up_and_repeats_are_charged_once(anon, package, activity):
    ids = [str(activity.id)] * 2
    body = (await quote(anon, package_id=str(package.id), activity_ids=ids)).json()
    assert body["subtotal"] == 2 * 500000 + 2 * 450000


async def test_missing_activity_is_an_error_not_a_smaller_bill(anon, activity):
    res = await quote(anon, activity_ids=[str(activity.id), "0" * 24])
    assert res.status_code == 404


async def test_draft_package_cannot_be_quoted(anon, package):
    await package.set({"status": PackageStatus.DRAFT})
    assert (await quote(anon, package_id=str(package.id))).status_code == 404


async def test_nothing_selected_is_rejected(anon):
    assert (await quote(anon)).status_code == 422


async def test_percent_promo_ignores_case(anon, activity, promo):
    await promo()
    body = (await quote(anon, activity_ids=[str(activity.id)], promo_code=" river10 ")).json()
    assert (body["discount"], body["total"]) == (90000, 810000)


async def test_fixed_promo_is_converted_for_usd(anon, activity, promo):
    await promo(discount_type=DiscountType.FIXED, discount_value=1500)
    ids = [str(activity.id)]
    assert (await quote(anon, activity_ids=ids, promo_code="RIVER10")).json()["discount"] == 150000
    usd = (await quote(anon, activity_ids=ids, promo_code="RIVER10", audience="FOREIGN")).json()
    assert usd["discount"] == 500  # LKR 1,500 at 300 = USD 5.00


async def test_discount_never_exceeds_the_price(anon, activity, promo):
    await promo(discount_type=DiscountType.FIXED, discount_value=10_000_000)
    body = (await quote(anon, activity_ids=[str(activity.id)], promo_code="RIVER10")).json()
    assert body["total"] == 0


async def test_package_promo_does_not_discount_extras(anon, package, activity, promo):
    await promo(package_ids=[str(package.id)])
    ids = [str(activity.id)]
    both = (await quote(anon, package_id=str(package.id), activity_ids=ids, promo_code="RIVER10")).json()
    assert both["discount"] == 100000
    assert (await quote(anon, activity_ids=ids, promo_code="RIVER10")).status_code == 422


@pytest.mark.parametrize(
    "changes", [{"date": trip_day(4)}, {"date": trip_day(16)}, {"promo_code": "NOPE"}], ids=["early", "late", "unknown"]
)
async def test_promo_refused(anon, activity, promo, changes):
    await promo()
    body = {"activity_ids": [str(activity.id)], "promo_code": "RIVER10", **changes}
    assert (await quote(anon, **body)).status_code == 422


async def test_inactive_promo_refused(anon, activity, promo):
    await promo(status=EventStatus.INACTIVE)
    assert (await quote(anon, activity_ids=[str(activity.id)], promo_code="RIVER10")).status_code == 422
