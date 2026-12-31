"""Config safety, headers, health, rate limits, emails and background jobs."""

import datetime as dt

import pytest
from pydantic import ValidationError

from app.adapters.ports import EmailMessage
from app.core.config import Settings
from app.core.time import local_today
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.settings.models import SiteSettings
from app.modules.users.models import User
from app.scripts.create_admin import create_or_reset
from app.worker import emails, tasks
from app.worker.queue import enqueue

SAFE = {
    "ENVIRONMENT": "production",
    "MONGODB_URI": "mongodb://db",
    "REDIS_URL": "redis://r",
    "JWT_ACCESS_SECRET": "a" * 40,
    "FIELD_ENCRYPTION_KEY": "b" * 40,
    "REVALIDATE_SECRET": "c" * 40,
    "COOKIE_SECURE": True,
    "CORS_ORIGINS": "https://a.lk,https://admin.a.lk",
    "EMAIL_PROVIDER": "smtp",
    "MEDIA_PROVIDER": "local",
}


def test_safe_production_config_loads():
    assert Settings(_env_file=None, **SAFE).CORS_ORIGINS == ["https://a.lk", "https://admin.a.lk"]


@pytest.mark.parametrize(
    "change",
    [
        {"JWT_ACCESS_SECRET": "short"},
        {"JWT_ACCESS_SECRET": "replace-me-with-a-long-random-value-please"},
        {"COOKIE_SECURE": False},
        {"CORS_ORIGINS": "http://a.lk"},
        {"EMAIL_PROVIDER": "console"},
        {"EMAIL_PROVIDER": "resend", "EMAIL_API_KEY": ""},
        {"MEDIA_PROVIDER": "cloudinary", "CLOUDINARY_API_SECRET": ""},
    ],
)
def test_unsafe_production_config_stops_startup(change):
    with pytest.raises(ValidationError, match="Unsafe production"):
        Settings(_env_file=None, **{**SAFE, **change})


async def test_health_metrics_and_headers(anon):
    health = await anon.http.get("/healthz", headers={"X-Request-ID": "trace-12345"})
    assert health.headers["x-request-id"] == "trace-12345"
    assert health.headers["x-content-type-options"] == "nosniff"
    assert (await anon.http.get("/readyz")).status_code == 200
    await anon.get("/packages/some-random-slug")
    metrics = (await anon.http.get("/metrics")).text
    assert 'route="/api/v1/packages/{slug}"' in metrics and "some-random-slug" not in metrics


async def test_cors_allows_only_our_sites(anon):
    def ask(origin: str):
        headers = {"Origin": origin, "Access-Control-Request-Method": "POST"}
        return anon.http.options("/api/v1/auth/login", headers=headers)

    assert (await ask("http://localhost:3001")).headers["access-control-allow-origin"] == "http://localhost:3001"
    assert "access-control-allow-origin" not in (await ask("https://evil.example")).headers


async def test_validation_errors_never_echo_the_password(anon):
    res = await anon.post("/auth/login", json={"email": "not-an-email", "password": "my-secret-pass"})
    assert res.status_code == 422 and "my-secret-pass" not in res.text and res.json()["request_id"]


async def test_login_is_rate_limited(anon):
    codes = [
        (await anon.post("/auth/login", json={"email": "x@test.lk", "password": "x"})).status_code for _ in range(11)
    ]
    assert codes[-1] == 429 and codes[0] == 401


async def test_broker_outage_does_not_break_requests():
    class Broken:
        name = "broken"

        def apply_async(self, **_):
            raise ConnectionError("redis is down")

    await enqueue(Broken(), 1)


# ── Emails ────────────────────────────────────────────────────────────────────
def booking(**changes) -> Booking:
    base = {
        "reference": "KR-26-ABC234",
        "customer_id": "1",
        "package_title": "Classic",
        "date": local_today() + dt.timedelta(days=1),
        "slot": "08:00",
        "guests": {"adults": 2, "children": 0},
        "contact": {"name": "<b>Eve</b>", "email": "eve@test.lk", "phone": "077"},
        "price_snapshot": {"total": 900000, "currency": "LKR"},
    }
    return Booking(**{**base, **changes})


async def test_emails_escape_customer_text():
    site = SiteSettings(email="desk@test.lk")
    b = booking(notes="<img src=x>")
    message = emails.booking_email(b, "confirmed", site)
    assert "&lt;b&gt;Eve" in message.html and "<b>Eve" not in message.html
    assert "LKR 9,000.00" in message.html and "KR-26-ABC234" in message.subject
    alert = emails.admin_alert_email(b, site)
    assert alert is not None and alert.to == "desk@test.lk" and "<img" not in alert.html
    assert emails.admin_alert_email(b, SiteSettings()) is None


async def test_reminders_go_once_and_survive_a_bad_address(monkeypatch):
    sent: list[EmailMessage] = []

    class Fake:
        async def send(self, message: EmailMessage) -> None:
            if message.to == "bad@test.lk":
                raise RuntimeError("bounced")
            sent.append(message)

    monkeypatch.setattr(tasks, "get_email_adapter", Fake)
    contact = {"name": "B", "email": "bad@test.lk", "phone": "077"}
    await booking(status=BookingStatus.CONFIRMED, contact=contact, reference="KR-1").insert()
    await booking(status=BookingStatus.CONFIRMED, reference="KR-2").insert()
    await booking(reference="KR-3").insert()  # not confirmed
    await tasks.deliver_reminders()
    await tasks.deliver_reminders()
    assert [m.to for m in sent] == ["eve@test.lk"]


async def test_each_job_delivers(monkeypatch):
    sent: list[EmailMessage] = []

    class Fake:
        async def send(self, message: EmailMessage) -> None:
            sent.append(message)

    monkeypatch.setattr(tasks, "get_email_adapter", Fake)
    await SiteSettings.find_one().set({"email": "desk@test.lk"})
    b = booking()
    await b.insert()
    await tasks.deliver_booking_email(str(b.id), "received")
    await tasks.deliver_admin_alert(str(b.id))
    await tasks.deliver_reset("eve@test.lk", "Eve", "tok")
    assert [m.to for m in sent] == ["eve@test.lk", "desk@test.lk", "eve@test.lk"]
    assert "/reset-password#token=tok" in sent[-1].text


async def test_cli_recovers_a_locked_out_admin():
    from app.modules.users.models import UserRole

    await create_or_reset("Boss@Test.lk", "Boss", "first long password", UserRole.SUPER_ADMIN)
    await User.find_one().set({"mfa_enabled": True, "failed_logins": 4})
    await create_or_reset("boss@test.lk", "Boss", "second long password", UserRole.SUPER_ADMIN)
    user = await User.find_one()
    assert await User.count() == 1 and not user.mfa_enabled and user.failed_logins == 0


async def test_smtp_and_resend_adapters(monkeypatch):
    import httpx

    from app.adapters.email import resend, smtp

    message = EmailMessage(to="a@test.lk", subject="Hi", html="<p>Hi</p>", text="Hi")
    delivered = []

    class FakeSmtp:
        def __init__(self, *_, **__):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def send_message(self, mime):
            delivered.append(mime)

    monkeypatch.setattr(smtp.smtplib, "SMTP", FakeSmtp)
    await smtp.SmtpEmailAdapter().send(message)
    assert delivered[0]["To"] == "a@test.lk" and delivered[0].is_multipart()

    real = httpx.AsyncClient
    status = {"code": 200}
    transport = httpx.MockTransport(lambda _: httpx.Response(status["code"], json={}))
    monkeypatch.setattr(resend.httpx, "AsyncClient", lambda **_: real(transport=transport))
    await resend.ResendEmailAdapter().send(message)
    status["code"] = 422
    with pytest.raises(RuntimeError):  # raising makes Celery retry
        await resend.ResendEmailAdapter().send(message)


async def test_admin_search_calendar_and_customers(admin, customer, activity):
    from app.tests.helpers import order, trip_day

    guest = await customer()
    created = (await guest.post("/bookings/checkout", json=order(activity_ids=[str(activity.id)]))).json()
    month = (await admin.get("/admin/bookings/calendar", params={"month": trip_day()[:7]})).json()
    assert month["bookings_by_date"][trip_day()][0]["reference"] == created["reference"]
    filters = {"status": "PENDING_APPROVAL", "date_from": trip_day(1), "date_to": trip_day(20)}
    assert (await admin.get("/admin/bookings", params=filters)).json()["total"] == 1
    assert (await admin.get("/admin/customers", params={"q": "test guest"})).json()[0]["bookings_count"] == 1
    changed = await guest.patch("/customer-auth/me", json={"country": "France"})
    assert changed.json()["country"] == "France"
