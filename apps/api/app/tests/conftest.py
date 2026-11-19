"""Shared pytest fixtures."""
from __future__ import annotations

import os
import pytest

# Set env vars BEFORE any app imports so pydantic-settings doesn't fail
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_ACCESS_SECRET", "test_access_secret_32_chars_long_!")
os.environ.setdefault("JWT_REFRESH_SECRET", "test_refresh_secret_32_chars_long!")
os.environ.setdefault("OTP_PEPPER", "test_otp_pepper_secret_32_chars_!")
os.environ.setdefault("FIELD_ENCRYPTION_KEY", "01234567890123456789012345678901")
os.environ.setdefault("CLOUDINARY_CLOUD_NAME", "demo")
os.environ.setdefault("CLOUDINARY_API_KEY", "123")
os.environ.setdefault("CLOUDINARY_API_SECRET", "abc")
os.environ.setdefault("REVALIDATE_SECRET", "test_revalidate_secret_32_chars!!")

