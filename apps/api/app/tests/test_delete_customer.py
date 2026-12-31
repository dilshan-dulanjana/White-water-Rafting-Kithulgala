import pytest

from app.modules.audit.models import AuditLog
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.content.models import Review
from app.modules.customers.models import Customer, PasswordReset
from app.modules.users.models import Session, UserRole
from app.tests.helpers import PASSWORD, order
from app.worker.tasks import deliver_booking_email

PERSONAL = ("Nimal Perera", "nimal@test.lk", "555 0147", "bad knee", "paid by his wife", "Loved it")


@pytest.fixture
async def boss(staff):
    return await staff(UserRole.SUPER_ADMIN)


@pytest.fixture
async def guest(customer, activity, boss):
    """A customer with a finished, paid and reviewed trip."""
    api = await customer("nimal@test.lk", name="Nimal Perera", phone="+94 77 555 0147")
    booked = await api.post("/bookings/checkout", json=order(activity_ids=[str(activity.id)], notes="bad knee"))
    booking_id = booked.json()["id"]
    assert (await boss.post(f"/admin/bookings/{booking_id}/confirm")).status_code == 200
    paid = {"payment_method": "ON_SITE_CASH", "payment_notes": "paid by his wife", "mark_completed": True}
    assert (await boss.post(f"/admin/bookings/{booking_id}/mark-paid", json=paid)).status_code == 200
    review = {"rating": 5, "comment": "Loved it, see you again"}
    assert (await api.post(f"/customer-auth/bookings/{booking_id}/review", json=review)).status_code == 201
    await api.post("/customer-auth/forgot-password", json={"email": "nimal@test.lk"})
    return api


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.BOOKING_AGENT, UserRole.CONTENT_EDITOR])
async def test_only_a_super_admin_may_delete(staff, guest, role):
    api = await staff(role)
    assert (await api.delete(f"/admin/customers/{guest.id}")).status_code == 403
    assert await Customer.count() == 1


async def test_nothing_personal_is_left(boss, guest):
    before = await _everything()
    assert all(text in before for text in PERSONAL)  # otherwise the check below proves nothing
    assert (await boss.delete(f"/admin/customers/{guest.id}")).status_code == 204
    after = await _everything()
    assert [text for text in PERSONAL if text in after] == []
    assert await Customer.count() == await Review.count() == await PasswordReset.count() == 0
    assert await Session.find(Session.kind == "customer").count() == 0


async def _everything() -> str:
    """Every stored document of every collection, as text."""
    db = Customer.get_pymongo_collection().database
    return "".join([str(await db[name].find().to_list()) for name in await db.list_collection_names()])


async def test_the_business_keeps_its_records(boss, guest):
    summary = (await boss.get("/admin/reports/summary")).json()
    before = await Booking.find_one()
    await boss.delete(f"/admin/customers/{guest.id}")
    after = await Booking.find_one()
    kept = {"reference", "date", "slot", "guests", "activities", "price_snapshot", "status", "paid_amount", "paid_at"}
    assert after.model_dump(include=kept) == before.model_dump(include=kept)
    assert after.contact["name"] == "Deleted customer"
    assert (await boss.get(f"/admin/bookings/{after.id}")).status_code == 200
    now = (await boss.get("/admin/reports/summary")).json()
    assert {k: v for k, v in now.items() if "customer" not in k} == {
        k: v for k, v in summary.items() if "customer" not in k
    }


async def test_the_customer_is_signed_out_and_may_return(boss, guest, customer):
    await boss.delete(f"/admin/customers/{guest.id}")
    assert (await guest.get("/customer-auth/me")).status_code == 401
    assert (await guest.post("/customer-auth/refresh")).status_code == 401
    login = {"email": "nimal@test.lk", "password": PASSWORD}
    assert (await guest.post("/customer-auth/login", json=login)).status_code == 401
    again = await customer("nimal@test.lk")
    assert (await again.get("/customer-auth/bookings")).json() == []


async def test_other_customers_are_untouched(boss, guest, customer, activity):
    other = await customer("other@test.lk")
    await other.post("/bookings/checkout", json=order(activity_ids=[str(activity.id)], slot="11:00"))
    await boss.delete(f"/admin/customers/{guest.id}")
    assert (await other.get("/customer-auth/bookings")).json()[0]["contact"]["email"] == "other@test.lk"


@pytest.mark.parametrize("status", [BookingStatus.PENDING_APPROVAL, BookingStatus.CONFIRMED])
async def test_an_open_booking_must_be_settled_first(boss, guest, status):
    booking = await Booking.find_one()
    await booking.set({Booking.status: status})
    res = await boss.delete(f"/admin/customers/{guest.id}")
    assert res.status_code == 409 and booking.reference in res.text
    assert await Customer.count() == 1 and (await Booking.find_one()).contact["name"] == "Nimal Perera"


async def test_it_is_logged_without_the_name(boss, guest):
    await boss.delete(f"/admin/customers/{guest.id}")
    entry = await AuditLog.find_one(AuditLog.action == "DELETE_CUSTOMER")
    assert (entry.actor_id, entry.resource_id, entry.metadata) == (boss.id, guest.id, {"bookings_kept": 1})
    assert (await boss.delete(f"/admin/customers/{guest.id}")).status_code == 404


async def test_an_email_still_in_the_queue_is_dropped(boss, guest, monkeypatch):
    await boss.delete(f"/admin/customers/{guest.id}")
    monkeypatch.setattr("app.worker.tasks.get_email_adapter", lambda: pytest.fail("tried to send an email"))
    await deliver_booking_email(str((await Booking.find_one()).id), "cancelled")
