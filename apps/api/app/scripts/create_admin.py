"""
Create or update the first admin user from CLI.
Usage:
    python -m app.scripts.create_admin --email admin@kithulgalarafting.com --name "Owner"
"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import os
from datetime import UTC, datetime

from app.core.security import hash_password
from app.db.init import init_beanie_db
from app.modules.users.models import User, UserRole, UserStatus


async def _create_or_update(email: str, name: str, password: str, role: UserRole) -> None:
    await init_beanie_db()
    existing = await User.find_one(User.email == email.lower())
    pw_hash = hash_password(password)
    if existing:
        existing.name = name
        existing.password_hash = pw_hash
        existing.role = role
        existing.status = UserStatus.ACTIVE
        existing.failed_logins = 0
        existing.locked_until = None
        existing.updated_at = datetime.now(UTC)
        await existing.save()
        print(f"Updated existing admin user: {existing.email} ({existing.role})")
    else:
        user = User(
            name=name,
            email=email.lower(),
            password_hash=pw_hash,
            role=role,
            status=UserStatus.ACTIVE,
        )
        await user.insert()
        print(f"Created admin user: {user.email} ({user.role})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update an admin user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", default=UserRole.SUPER_ADMIN.value, choices=[r.value for r in UserRole])
    args = parser.parse_args()

    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Admin password (min 8 chars): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters long.")

    asyncio.run(_create_or_update(args.email, args.name, password, UserRole(args.role)))


if __name__ == "__main__":
    main()
