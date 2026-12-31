"""Password hashing, access tokens, random tokens and field encryption."""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken
from starlette.concurrency import run_in_threadpool

from app.core.config import settings

TokenKind = Literal["staff", "customer", "mfa"]
_ALGORITHM = "HS256"

# Argon2id, 64 MB memory, 3 passes – at or above the OWASP recommendation.
_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)
# Verified against when the account does not exist, so response time does not reveal
# which email addresses are registered.
_DUMMY_HASH = _ph.hash(secrets.token_urlsafe(16))


def _verify(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plain)
    except (VerificationError, InvalidHashError):
        return False


async def hash_password(plain: str) -> str:
    # Argon2 is deliberately slow; a worker thread keeps the event loop free.
    return await run_in_threadpool(_ph.hash, plain)


async def verify_password(plain: str, hashed: str | None) -> bool:
    matches = await run_in_threadpool(_verify, plain, hashed or _DUMMY_HASH)
    return matches and bool(hashed)


def password_needs_rehash(hashed: str) -> bool:
    return _ph.check_needs_rehash(hashed)


def create_token(subject: str, kind: TokenKind, minutes: int | None = None) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": subject,
        "typ": kind,
        "iat": now,
        "exp": now + timedelta(minutes=minutes or settings.ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(claims, settings.JWT_ACCESS_SECRET, algorithm=_ALGORITHM)


def decode_token(token: str, kind: TokenKind) -> str:
    """Return the subject, or raise jwt.PyJWTError. A customer token never passes as staff."""
    claims: dict[str, Any] = jwt.decode(
        token, settings.JWT_ACCESS_SECRET, algorithms=[_ALGORITHM], options={"require": ["exp", "sub", "typ"]}
    )
    if claims["typ"] != kind:
        raise jwt.InvalidTokenError("Wrong token type")
    return str(claims["sub"])


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw: str) -> str:
    """For high-entropy random tokens only (refresh, reset) – never for passwords."""
    return hashlib.sha256(raw.encode()).hexdigest()


def _fernet() -> Fernet:
    key = hashlib.sha256(settings.FIELD_ENCRYPTION_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_field(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_field(cipher: str) -> str:
    try:
        return _fernet().decrypt(cipher.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError("Encrypted field cannot be read: FIELD_ENCRYPTION_KEY changed?") from exc
