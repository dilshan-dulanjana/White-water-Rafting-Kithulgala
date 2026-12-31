import asyncio
import datetime as dt

import pyotp
import pytest

from app.core.time import utcnow
from app.modules.customers.models import Customer, PasswordReset
from app.modules.users.models import Session, User, UserRole
from app.tests.helpers import PASSWORD

REGISTER = {"name": "Nimal", "email": "nimal@test.lk", "phone": "0771234567", "password": PASSWORD}


async def test_refresh_cookie_is_locked_down(anon):
    res = await anon.post("/customer-auth/register", json=REGISTER)
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api/v1/customer-auth" in cookie
    assert "password" not in res.text


async def test_wrong_email_and_wrong_password_look_the_same(customer, anon):
    await customer()
    wrong = [
        await anon.post("/customer-auth/login", json={"email": e, "password": "nope-nope"})
        for e in ("guest@test.lk", "nobody@test.lk")
    ]
    assert [r.status_code for r in wrong] == [401, 401]
    assert wrong[0].json()["detail"] == wrong[1].json()["detail"]


async def test_registering_cannot_take_over_an_existing_record(anon):
    await Customer(name="Old Guest", email="nimal@test.lk").insert()  # no password yet
    assert (await anon.post("/customer-auth/register", json=REGISTER)).status_code == 409


async def test_lockout_after_five_wrong_passwords(customer, anon):
    await customer()
    login = {"email": "guest@test.lk", "password": "wrong"}
    for _ in range(5):
        await anon.post("/customer-auth/login", json=login)
    res = await anon.post("/customer-auth/login", json={**login, "password": PASSWORD})
    assert res.status_code == 401 and "Try again in" in res.json()["detail"]
    await Customer.find_one().set({"locked_until": utcnow() - dt.timedelta(seconds=1)})
    assert (await anon.post("/customer-auth/login", json={**login, "password": PASSWORD})).status_code == 200


async def test_refresh_rotates_and_stolen_token_kills_the_family(customer):
    guest = await customer()
    old = guest.http.cookies["kr_customer"]
    assert (await guest.post("/customer-auth/refresh")).status_code == 200
    new = guest.http.cookies["kr_customer"]
    assert new != old
    await Session.find(Session.rotated_at != None).update(  # noqa: E711
        {"$set": {"rotated_at": utcnow() - dt.timedelta(minutes=5)}}
    )

    async def refresh_with(token: str) -> int:
        guest.http.cookies.clear()
        return (await guest.post("/customer-auth/refresh", headers={"Cookie": f"kr_customer={token}"})).status_code

    assert await refresh_with(old) == 401
    assert await refresh_with(new) == 401  # the thief's copy is dead too


async def test_two_tabs_refreshing_together_stay_signed_in(customer):
    guest = await customer()
    results = await asyncio.gather(*(guest.post("/customer-auth/refresh") for _ in range(3)))
    assert [r.status_code for r in results] == [200, 200, 200]


async def test_logout_ends_the_session(customer):
    guest = await customer()
    token = guest.http.cookies["kr_customer"]
    assert (await guest.post("/customer-auth/logout")).status_code == 204
    res = await guest.post("/customer-auth/refresh", headers={"Cookie": f"kr_customer={token}"})
    assert res.status_code == 401


async def test_other_sites_cannot_use_the_cookie(customer):
    guest = await customer()
    res = await guest.post("/customer-auth/refresh", headers={"Origin": "https://evil.example"})
    assert res.status_code == 403


async def test_password_reset_flow(customer, anon, outbox):
    guest = await customer()
    res = await anon.post("/customer-auth/forgot-password", json={"email": "guest@test.lk"})
    unknown = await anon.post("/customer-auth/forgot-password", json={"email": "nobody@test.lk"})
    assert (res.status_code, res.json()) == (unknown.status_code, unknown.json())
    assert len(outbox) == 1
    token = outbox[0][-1]
    assert token not in str(await PasswordReset.find_one())  # only the hash is stored

    body = {"token": token, "password": "a brand new password"}
    assert (await anon.post("/customer-auth/reset-password", json=body)).status_code == 200
    assert (await anon.post("/customer-auth/reset-password", json=body)).status_code == 422
    assert (await guest.post("/customer-auth/refresh")).status_code == 401  # signed out everywhere
    login = {"email": "guest@test.lk", "password": "a brand new password"}
    assert (await anon.post("/customer-auth/login", json=login)).status_code == 200


async def test_expired_reset_link(customer, anon, outbox):
    await customer()
    await anon.post("/customer-auth/forgot-password", json={"email": "guest@test.lk"})
    await PasswordReset.find_one().set({"expires_at": utcnow() - dt.timedelta(minutes=1)})
    res = await anon.post("/customer-auth/reset-password", json={"token": outbox[0][-1], "password": PASSWORD})
    assert res.status_code == 422


# ── Staff ─────────────────────────────────────────────────────────────────────
async def test_customer_and_staff_tokens_do_not_mix(customer, admin):
    assert (await (await customer()).get("/admin/bookings")).status_code == 401
    assert (await admin.get("/customer-auth/me")).status_code == 401


@pytest.mark.parametrize("header", ["", "Bearer", "Bearer junk", "Basic abc"])
async def test_bad_tokens(anon, header):
    assert (await anon.get("/admin/me", headers={"Authorization": header})).status_code == 401


async def test_two_step_sign_in(admin, anon):
    secret = (await admin.post("/admin/me/mfa/setup")).json()["secret"]
    stored = await User.find_one()
    assert secret not in (stored.mfa_secret_enc or "")
    now = pyotp.TOTP(secret).now()
    assert (await admin.post("/admin/me/mfa/enable", json={"code": now})).json()["mfa_enabled"] is True

    login = (await anon.post("/auth/login", json={"email": "admin@test.lk", "password": PASSWORD})).json()
    assert login["mfa_required"] is True and "access_token" not in login
    assert (await anon.get("/admin/me", headers={"Authorization": f"Bearer {login['mfa_token']}"})).status_code == 401
    replay = {"mfa_token": login["mfa_token"], "code": now}
    assert (await anon.post("/auth/mfa", json=replay)).status_code == 401  # each code works once
    await stored.set({"mfa_last_step": 0})
    assert "access_token" in (await anon.post("/auth/mfa", json=replay)).json()


async def test_password_change_signs_out_other_devices(admin, anon):
    await anon.post("/auth/login", json={"email": "admin@test.lk", "password": PASSWORD})
    body = {"current_password": PASSWORD, "new_password": "another long password"}
    wrong = {**body, "current_password": "wrong"}
    assert (await admin.post("/admin/me/password", json=wrong)).status_code == 403
    assert (await admin.post("/admin/me/password", json=body)).status_code == 204
    assert (await anon.post("/auth/refresh")).status_code == 401
    assert (await admin.post("/auth/refresh")).status_code == 200


async def test_suspension_applies_immediately(staff):
    boss, agent = await staff(UserRole.SUPER_ADMIN), await staff(UserRole.BOOKING_AGENT)
    assert (await agent.get("/admin/bookings")).status_code == 200
    await boss.patch(f"/admin/users/{agent.id}", json={"status": "SUSPENDED"})
    assert (await agent.get("/admin/bookings")).status_code == 403
    assert (await agent.post("/auth/refresh")).status_code == 401
