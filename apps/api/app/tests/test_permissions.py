import pytest

from app.main import app
from app.modules.users.models import UserRole
from app.tests.helpers import PASSWORD

NEW = {"name": "New Person", "email": "new@test.lk", "password": PASSWORD}
CAN = {
    UserRole.SUPER_ADMIN: {"bookings", "packages", "users", "settings", "audit-logs", "customers", "reports/summary"},
    UserRole.ADMIN: {"bookings", "packages", "users", "settings", "audit-logs", "customers", "reports/summary"},
    UserRole.CONTENT_EDITOR: {"packages"},
    UserRole.BOOKING_AGENT: {"bookings", "customers", "reports/summary"},
}


@pytest.mark.parametrize("role", list(UserRole))
async def test_role_matrix(staff, role):
    api = await staff(role)
    for path in CAN[UserRole.SUPER_ADMIN]:
        res = await api.get(f"/admin/{path}")
        assert res.status_code == (200 if path in CAN[role] else 403), path


def _admin_operations() -> list[tuple[str, str]]:
    paths = app.openapi()["paths"]
    return [(m, p) for p, ops in paths.items() if p.startswith("/api/v1/admin") for m in ops]


async def test_every_admin_endpoint_needs_a_sign_in(anon):
    operations = _admin_operations()
    assert len(operations) > 40
    for method, path in operations:
        res = await anon.http.request(method, path, json={})
        assert res.status_code == 401, f"{method} {path} -> {res.status_code}"


async def test_admin_cannot_create_or_become_super_admin(staff):
    boss, admin = await staff(UserRole.SUPER_ADMIN), await staff(UserRole.ADMIN)
    for role in ("ADMIN", "SUPER_ADMIN"):
        assert (await admin.post("/admin/users", json={**NEW, "role": role})).status_code == 403
    assert (await admin.patch(f"/admin/users/{admin.id}", json={"role": "SUPER_ADMIN"})).status_code == 403
    assert (await admin.patch(f"/admin/users/{boss.id}", json={"password": PASSWORD})).status_code == 403
    visible = {u["role"] for u in (await admin.get("/admin/users")).json()}
    assert "SUPER_ADMIN" not in visible


async def test_admin_manages_staff(staff):
    admin = await staff(UserRole.ADMIN)
    created = await admin.post("/admin/users", json={**NEW, "role": "BOOKING_AGENT"})
    assert created.status_code == 201 and "password" not in created.text
    user_id = created.json()["id"]
    assert (await admin.patch(f"/admin/users/{user_id}", json={"role": "ADMIN"})).status_code == 403
    assert (await admin.patch(f"/admin/users/{user_id}", json={"role": "CONTENT_EDITOR"})).status_code == 200
    log = (await admin.get("/admin/audit-logs")).json()
    assert log["items"][0]["action"] == "UPDATE_USER" and log["items"][0]["actor_name"]


async def test_super_admin_creates_admins(staff):
    boss = await staff(UserRole.SUPER_ADMIN)
    assert (await boss.post("/admin/users", json={**NEW, "role": "ADMIN"})).status_code == 201
    assert (await boss.patch(f"/admin/users/{boss.id}", json={"status": "SUSPENDED"})).status_code == 403
