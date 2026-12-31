"""TOTP two-step verification for staff (Google Authenticator, 1Password, ...)."""

from __future__ import annotations

import hmac
import time

import pyotp

from app.core.errors import UnauthorizedError
from app.core.rate_limit import enforce
from app.core.security import decrypt_field
from app.modules.users.models import User

ISSUER = "Kithulgala Rafting"
_STEP = 30


async def check_code(user: User, code: str) -> None:
    """Accept a code once, allowing one step of clock drift. Raises when invalid."""
    await enforce("mfa", "5 per 5 minutes", str(user.id))
    if not user.mfa_secret_enc:
        raise UnauthorizedError("Two-step verification is not set up")
    totp = pyotp.TOTP(decrypt_field(user.mfa_secret_enc))
    now_step = int(time.time()) // _STEP
    for step in (now_step - 1, now_step, now_step + 1):
        if hmac.compare_digest(totp.at(step * _STEP), code):
            # Atomic: the same code cannot be replayed, even in parallel.
            result = await User.get_pymongo_collection().update_one(
                {"_id": user.id, "$or": [{"mfa_last_step": {"$lt": step}}, {"mfa_last_step": None}]},
                {"$set": {"mfa_last_step": step}},
            )
            if result.modified_count:
                user.mfa_last_step = step
                return
    raise UnauthorizedError("That code is not correct. Check the newest code in your app.")
