"""Create a staff account, or recover one (new password, unlocked, two-step sign-in reset).

ADMIN_PASSWORD=... python -m app.scripts.create_admin --email you@example.com --name "Your Name"
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os

from app.core.security import hash_password
from app.core.time import utcnow
from app.db.init import connect, disconnect
from app.modules.audit.service import log_action
from app.modules.auth import sessions
from app.modules.users.models import User, UserRole, UserStatus

MIN_LENGTH = 12


async def create_or_reset(email: str, name: str, password: str, role: UserRole) -> str:
    email = email.strip().lower()
    password_hash = await hash_password(password)
    user = await User.find_one(User.email == email)
    if user is None:
        user = User(name=name, email=email, password_hash=password_hash, role=role)
        await user.insert()
        done = "Created"
    else:
        user.name, user.password_hash, user.role, user.status = name, password_hash, role, UserStatus.ACTIVE
        user.failed_logins, user.locked_until = 0, None
        user.mfa_enabled, user.mfa_secret_enc = False, None
        user.updated_at = utcnow()
        await user.save()
        await sessions.revoke_all("staff", str(user.id))
        done = "Reset"
    await log_action("CLI_CREATE_ADMIN", "user", str(user.id), metadata={"role": role.value})
    return f"{done} {role.value} account"


async def _run(args: argparse.Namespace, password: str) -> None:
    await connect()
    try:
        print(await create_or_reset(args.email, args.name, password, UserRole(args.role)))
    finally:
        await disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", default=UserRole.SUPER_ADMIN.value, choices=[r.value for r in UserRole])
    args = parser.parse_args()
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass(f"Password (min {MIN_LENGTH} characters): ")
    if len(password) < MIN_LENGTH:
        raise SystemExit(f"The password must be at least {MIN_LENGTH} characters.")
    asyncio.run(_run(args, password))


if __name__ == "__main__":
    main()
