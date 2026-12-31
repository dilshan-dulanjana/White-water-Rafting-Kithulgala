"""Tests run against a real MongoDB: unique indexes and atomic updates are part of the design,
so faking the database would hide exactly the bugs that matter.

Each pytest-xdist worker gets its own database, so the suite runs in parallel.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from pathlib import Path

_worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
os.environ.update(
    ENVIRONMENT="test",
    MONGODB_URI=os.environ.get("TEST_MONGODB_URI", "mongodb://localhost:27017"),
    MONGODB_DB_NAME=f"kithulgala_test_{_worker}",
    REDIS_URL="redis://unused.invalid:6379/0",
    RATE_LIMIT_STORAGE_URI="memory://",
    JWT_ACCESS_SECRET="test-access-secret-that-is-long-enough",
    FIELD_ENCRYPTION_KEY="test-field-key-that-is-long-enough-too",
    REVALIDATE_SECRET="test-revalidate-secret-long-enough-xx",
    WEB_REVALIDATE_URL="",
    CORS_ORIGINS="http://localhost:3000,http://localhost:3001",
    MEDIA_PROVIDER="local",
    MEDIA_LOCAL_DIR=f"/tmp/kr-uploads-{_worker}",
    EMAIL_PROVIDER="console",
    ADMIN_ALERT_EMAIL="",
    COOKIE_SECURE="false",
    COOKIE_DOMAIN="",
)

import httpx  # noqa: E402
import pytest  # noqa: E402
from asgi_lifespan import LifespanManager  # noqa: E402

from app.core import rate_limit  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db import init as db  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.activities.models import Activity  # noqa: E402
from app.modules.packages.models import Package, PackageStatus  # noqa: E402
from app.modules.settings.models import SiteSettings  # noqa: E402
from app.modules.users.models import User, UserRole  # noqa: E402
from app.tests.helpers import PASSWORD, Api  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
async def _app() -> AsyncIterator[None]:
    async with LifespanManager(app):
        yield
        await db._client.drop_database(os.environ["MONGODB_DB_NAME"])


@pytest.fixture(scope="session")
async def _password_hash() -> str:
    return await hash_password(PASSWORD)  # Argon2 is slow on purpose: hash once


@pytest.fixture(autouse=True)
async def _clean() -> None:
    for model in db.DOCUMENT_MODELS:
        await model.get_pymongo_collection().delete_many({})
    await SiteSettings(time_slots=["08:00", "11:00", "14:00"]).insert()
    rate_limit._limiter.cache_clear()


@pytest.fixture(autouse=True)
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Background jobs that would have been queued, as (task name, *args)."""
    sent: list[tuple] = []

    async def capture(task, *args) -> None:
        sent.append((task.name, *args))

    monkeypatch.setattr("app.modules.bookings.service.enqueue", capture)
    monkeypatch.setattr("app.modules.customers.auth_router.enqueue", capture)
    return sent


@pytest.fixture
async def new_client() -> AsyncIterator[Callable[[], Api]]:
    """Every client has its own cookie jar, like a separate browser."""
    clients: list[httpx.AsyncClient] = []

    def make() -> Api:
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        clients.append(client)
        return Api(client)

    yield make
    for client in clients:
        await client.aclose()


@pytest.fixture
def anon(new_client) -> Api:
    return new_client()


@pytest.fixture
def staff(new_client, _password_hash):
    async def make(role: UserRole = UserRole.ADMIN, email: str = "") -> Api:
        email = email or f"{role.value.lower()}@test.lk"
        user = User(name=role.value.title(), email=email, role=role, password_hash=_password_hash)
        await user.insert()
        api = new_client()
        res = await api.post("/auth/login", json={"email": email, "password": PASSWORD})
        assert res.status_code == 200, res.text
        api.sign_in(res.json()["access_token"], str(user.id))
        return api

    return make


@pytest.fixture
async def admin(staff) -> Api:
    return await staff(UserRole.ADMIN)


@pytest.fixture
def customer(new_client):
    async def make(email: str = "guest@test.lk", **extra) -> Api:
        api = new_client()
        body = {"name": "Test Guest", "email": email, "phone": "+94 77 123 4567", "password": PASSWORD, **extra}
        res = await api.post("/customer-auth/register", json=body)
        assert res.status_code == 201, res.text
        api.sign_in(res.json()["access_token"], res.json()["customer"]["id"])
        return api

    return make


@pytest.fixture
async def activity() -> Activity:
    item = Activity(name="Rafting", slug="rafting", price_local=450000, price_foreign=3500)
    await item.insert()
    return item


@pytest.fixture
async def package() -> Package:
    tiers = [("LOCAL", "ADULT", 500000), ("LOCAL", "CHILD", 300000), ("FOREIGN", "ADULT", 4000)]
    item = Package(
        title="Classic",
        slug="classic",
        status=PackageStatus.PUBLISHED,
        pricing=[{"audience": a, "age_group": g, "currency": "", "amount": n} for a, g, n in tiers],
    )
    await item.insert()
    return item


@pytest.fixture
def uploads_dir() -> Path:
    return Path(os.environ["MEDIA_LOCAL_DIR"])
