import asyncio
import datetime as dt

import pytest

from app.core.time import local_today
from app.modules.availability.models import BlockedSlot
from app.modules.bookings.models import Booking, BookingStatus, SlotReservation
from app.modules.bookings.service import expire_overdue
from app.modules.customers.models import Customer
from app.modules.settings.models import SiteSettings
from app.modules.users.models import UserRole
from app.tests.helpers import order, trip_day


@pytest.fixture
def book(activity):
    async def make(api, **changes):
        return await api.post("/bookings/checkout", json=order(activity_ids=[str(activity.id)], **changes))

    return make


async def test_checkout_needs_an_account(anon, book):
    assert (await book(anon)).status_code == 401


async def test_checkout_saves_a_server_priced_request(customer, book, outbox):
    guest = await customer()
    res = await book(guest, total=1, price=1)  # client-sent prices are ignored
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "PENDING_APPROVAL"
    assert body["price_snapshot"]["total"] == 900000
    assert body["contact"]["email"] == "guest@test.lk"
    assert [job[0] for job in outbox] == ["send_booking_email", "send_admin_alert"]
    assert [b["id"] for b in (await guest.get("/customer-auth/bookings")).json()] == [body["id"]]


async def test_double_tap_makes_one_booking(customer, book):
    guest = await customer()
    assert (await book(guest)).status_code == 201
    assert (await book(guest)).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [{"date": trip_day(-1)}, {"date": trip_day(400)}, {"slot": "09:30"}, {"slot": "25:00"}, {"adults": 0}],
    ids=["past", "too far", "unlisted slot", "bad slot", "no adults"],
)
async def test_impossible_trips_are_refused(customer, book, changes):
    assert (await book(await customer(), **changes)).status_code == 422


@pytest.mark.parametrize("slot", ["ALL", "08:00"])
async def test_closed_times_are_refused(customer, book, slot):
    await BlockedSlot(date=dt.date.fromisoformat(trip_day()), slot=slot, reason="").insert()
    assert (await book(await customer())).status_code == 409


async def test_parallel_confirms_never_double_book(customer, book, admin):
    ids = [(await book(await customer(f"g{i}@test.lk"))).json()["id"] for i in range(5)]
    results = await asyncio.gather(*(admin.post(f"/admin/bookings/{i}/confirm") for i in ids))
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409, 409]
    assert await SlotReservation.count() == 1


async def test_same_booking_confirmed_twice_at_once(customer, book, admin, outbox):
    booking_id = (await book(await customer())).json()["id"]
    outbox.clear()
    results = await asyncio.gather(*(admin.post(f"/admin/bookings/{booking_id}/confirm") for _ in range(4)))
    assert [r.status_code for r in results].count(200) == 1
    assert await SlotReservation.count() == 1
    assert len(outbox) == 1


async def test_groups_per_slot_is_respected(customer, book, admin):
    await SiteSettings.find_one().set({"groups_per_slot": 2})
    ids = [(await book(await customer(f"g{i}@test.lk"))).json()["id"] for i in range(3)]
    codes = [(await admin.post(f"/admin/bookings/{i}/confirm")).status_code for i in ids]
    assert codes == [200, 200, 409]


async def test_confirmed_time_shows_as_booked_and_cancelling_frees_it(customer, book, admin):
    booking_id = (await book(await customer())).json()["id"]
    await admin.post(f"/admin/bookings/{booking_id}/confirm")
    other = await customer("other@test.lk")

    async def state() -> str:
        days = (await other.get("/availability/calendar", params={"month": trip_day()[:7]})).json()["days"]
        day = next(d for d in days if d["date"] == trip_day())
        return next(s["status"] for s in day["slots"] if s["slot"] == "08:00")

    assert await state() == "BOOKED"
    assert (await book(other)).status_code == 409
    res = await admin.post(f"/admin/bookings/{booking_id}/cancel", json={"reason": "High water"})
    assert res.json()["status_reason"] == "High water"
    assert await state() == "AVAILABLE"
    assert (await book(other)).status_code == 201


async def test_illegal_moves_are_refused(customer, book, admin):
    booking_id = (await book(await customer())).json()["id"]
    assert (await admin.post(f"/admin/bookings/{booking_id}/complete")).status_code == 409
    await admin.post(f"/admin/bookings/{booking_id}/reject", json={"reason": "Full"})
    assert (await admin.post(f"/admin/bookings/{booking_id}/confirm")).status_code == 409


async def test_payment_is_recorded_once(customer, book, admin):
    guest = await customer()
    booking_id = (await book(guest)).json()["id"]
    url = f"/admin/bookings/{booking_id}/mark-paid"
    assert (await admin.post(url, json={})).status_code == 409  # not confirmed yet
    await admin.post(f"/admin/bookings/{booking_id}/confirm")
    codes = [r.status_code for r in await asyncio.gather(*(admin.post(url, json={}) for _ in range(3)))]
    assert codes.count(200) == 1
    account = await Customer.get(guest.id)
    assert account.total_spent == 900000
    own = (await guest.get(f"/customer-auth/bookings/{booking_id}")).json()
    assert own["payment_status"] == "PAID"
    assert "payment_notes" not in own


async def test_customer_cancels_in_time_only(customer, book, admin):
    guest = await customer()
    soon = (await book(guest, date=trip_day(1), slot="14:00")).json()["id"]
    later = (await book(guest)).json()["id"]
    for booking_id in (soon, later):
        await admin.post(f"/admin/bookings/{booking_id}/confirm")
    assert (await guest.post(f"/customer-auth/bookings/{later}/cancel")).json()["status"] == "CANCELLED"
    assert (await guest.post(f"/customer-auth/bookings/{soon}/cancel")).status_code == 409


async def test_customers_cannot_touch_each_others_bookings(customer, book):
    booking_id = (await book(await customer())).json()["id"]
    stranger = await customer("stranger@test.lk")
    assert (await stranger.get(f"/customer-auth/bookings/{booking_id}")).status_code == 404
    assert (await stranger.post(f"/customer-auth/bookings/{booking_id}/cancel")).status_code == 404
    assert (await stranger.get("/customer-auth/bookings")).json() == []


async def test_review_only_after_the_trip_and_only_once(customer, book, admin, anon):
    guest = await customer()
    booking_id = (await book(guest)).json()["id"]
    url, body = f"/customer-auth/bookings/{booking_id}/review", {"rating": 5, "comment": "Great day on the river"}
    assert (await guest.post(url, json=body)).status_code == 409
    await Booking.find_one().set({"status": BookingStatus.COMPLETED})
    assert (await guest.post(url, json=body)).status_code == 201
    assert (await guest.post(url, json=body)).status_code == 409

    assert (await anon.get("/content/reviews")).json() == []  # hidden until staff feature it
    review = (await admin.get("/admin/content/reviews")).json()[0]
    assert review["is_verified"] is True
    await admin.patch(f"/admin/content/reviews/{review['id']}", json={"is_featured": True})
    assert len((await anon.get("/content/reviews")).json()) == 1


async def test_unanswered_requests_expire_after_the_day(customer, book):
    await book(await customer())
    booking = await Booking.find_one()
    assert await expire_overdue() == 0
    await booking.set({"date": local_today() - dt.timedelta(days=1)})
    assert await expire_overdue() == 1
    assert (await Booking.get(booking.id)).status == BookingStatus.EXPIRED


async def test_search_treats_input_as_text(customer, book, admin):
    await book(await customer())
    assert (await admin.get("/admin/bookings", params={"q": "guest@"})).json()["total"] == 1
    assert (await admin.get("/admin/bookings", params={"q": ".*"})).json()["total"] == 0


async def test_report_keeps_currencies_apart(customer, book, staff):
    agent = await staff(UserRole.BOOKING_AGENT)
    jobs = [("a@test.lk", "08:00", "LOCAL"), ("b@test.lk", "11:00", "FOREIGN")]
    for email, slot, audience in jobs:
        booking_id = (await book(await customer(email), slot=slot, audience=audience)).json()["id"]
        await agent.post(f"/admin/bookings/{booking_id}/confirm")
        await agent.post(f"/admin/bookings/{booking_id}/mark-paid", json={"mark_completed": False})
    body = (await agent.get("/admin/reports/summary", params={"month": trip_day()[:7]})).json()
    assert body["month_paid_by_currency"] == {"LKR": 900000, "USD": 7000}
    assert body["month_paid_revenue"] == 900000 + 7000 * 300
    assert body["revenue_by_month"][-1]["amount"] == body["month_paid_revenue"]
    assert len(body["upcoming"]) == 2
