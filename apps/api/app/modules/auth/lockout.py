"""Per-account lockout, identical for staff and customers."""

from __future__ import annotations

from datetime import timedelta

from app.core.errors import UnauthorizedError
from app.core.time import utcnow
from app.modules.customers.models import Customer
from app.modules.users.models import User

MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)


def ensure_not_locked(account: User | Customer | None) -> None:
    if account and account.locked_until and account.locked_until > utcnow():
        minutes = int((account.locked_until - utcnow()).total_seconds() // 60) + 1
        raise UnauthorizedError(f"Too many wrong passwords. Try again in {minutes} minutes.")


async def record_failure(account: User | Customer) -> None:
    # $inc, not read-modify-write: parallel guesses must all be counted.
    collection = type(account).get_pymongo_collection()
    await collection.update_one({"_id": account.id}, {"$inc": {"failed_logins": 1}})
    await collection.update_one(
        {"_id": account.id, "failed_logins": {"$gte": MAX_FAILED_LOGINS}},
        {"$set": {"failed_logins": 0, "locked_until": utcnow() + LOCKOUT}},
    )


async def record_success(account: User | Customer) -> None:
    await (
        type(account)
        .get_pymongo_collection()
        .update_one({"_id": account.id}, {"$set": {"failed_logins": 0, "locked_until": None}})
    )
