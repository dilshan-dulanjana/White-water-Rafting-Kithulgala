"""
JWT + cookie helpers, Argon2id password hashing, OTP generation.
All secrets come from settings – nothing is hard-coded.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Argon2id password hashing ─────────────────────────────────────────────────
# time_cost=3, memory_cost=65536 (64 MB), parallelism=4 are OWASP-recommended defaults.
_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)


def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plain)
    except VerifyMismatchError:
        return False


def password_needs_rehash(hashed: str) -> bool:
    return _ph.check_needs_rehash(hashed)


# ── JWT ───────────────────────────────────────────────────────────────────────
_ALGORITHM = "HS256"


def create_access_token(payload: dict[str, Any]) -> str:
    data = payload.copy()
    data["exp"] = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_MINUTES)
    data["iat"] = datetime.now(UTC)
    return jwt.encode(data, settings.JWT_ACCESS_SECRET, algorithm=_ALGORITHM)


def create_refresh_token(payload: dict[str, Any]) -> str:
    data = payload.copy()
    data["exp"] = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_DAYS)
    data["iat"] = datetime.now(UTC)
    return jwt.encode(data, settings.JWT_REFRESH_SECRET, algorithm=_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_ACCESS_SECRET, algorithms=[_ALGORITHM])  # type: ignore[no-any-return]


def decode_refresh_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_REFRESH_SECRET, algorithms=[_ALGORITHM])  # type: ignore[no-any-return]


# ── OTP (email verification) ──────────────────────────────────────────────────
OTP_LENGTH = 6


def generate_otp() -> str:
    """Return a 6-digit cryptographically random OTP."""
    return "".join(str(secrets.randbelow(10)) for _ in range(OTP_LENGTH))


def hash_otp(otp: str) -> str:
    """HMAC-SHA256 of the OTP with the pepper.  Stored in DB instead of plaintext."""
    return hmac.new(
        settings.OTP_PEPPER.encode(),
        otp.encode(),
        hashlib.sha256,
    ).hexdigest()


def verify_otp(otp: str, stored_hash: str) -> bool:
    """Constant-time comparison to prevent timing attacks."""
    return hmac.compare_digest(hash_otp(otp), stored_hash)


# ── Secure random token (for revalidation secrets etc.) ──────────────────────
def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)

