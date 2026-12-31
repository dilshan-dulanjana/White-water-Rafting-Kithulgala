"""
Typed settings loaded from environment variables (and .env in development).
The app refuses to start when a required variable is missing, or when a
production deployment still has a placeholder or weak value.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_PLACEHOLDER_HINTS = ("replace", "change-me", "changeme", "example", "secret_string")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore")

    # ── App ───────────────────────────────────────────────────────────────────
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    RELEASE: str = "dev"  # git SHA, set by CD so logs/metrics say which build is running
    SITE_URL: str = "http://localhost:3000"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:3001"]
    )
    BUSINESS_TIMEZONE: str = "Asia/Colombo"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        return [o.strip().rstrip("/") for o in v.split(",") if o.strip()] if isinstance(v, str) else v

    # ── Data stores ───────────────────────────────────────────────────────────
    MONGODB_URI: str
    MONGODB_DB_NAME: str = "kithulgala"
    REDIS_URL: str
    RATE_LIMIT_STORAGE_URI: str = ""  # defaults to REDIS_URL; "memory://" in tests

    # ── Auth / crypto ─────────────────────────────────────────────────────────
    JWT_ACCESS_SECRET: str
    ACCESS_TOKEN_MINUTES: int = Field(default=15, ge=1, le=60)
    REFRESH_TOKEN_DAYS: int = Field(default=14, ge=1, le=90)
    FIELD_ENCRYPTION_KEY: str  # any long random string; an AES key is derived from it
    COOKIE_DOMAIN: str = ""
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # ── Media ─────────────────────────────────────────────────────────────────
    MEDIA_PROVIDER: Literal["local", "cloudinary"] = "cloudinary"
    MEDIA_LOCAL_DIR: str = "/data/uploads"
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""

    # ── Email ─────────────────────────────────────────────────────────────────
    EMAIL_PROVIDER: Literal["console", "smtp", "resend"] = "console"
    EMAIL_API_KEY: str = ""
    EMAIL_FROM: str = "Kithulgala Rafting <bookings@localhost>"
    ADMIN_ALERT_EMAIL: str = ""  # new-booking alerts; falls back to the email in Site Settings
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_STARTTLS: bool = False

    # ── Next.js on-demand revalidation ────────────────────────────────────────
    REVALIDATE_SECRET: str
    WEB_REVALIDATE_URL: str = ""

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @model_validator(mode="after")
    def _refuse_unsafe_production(self) -> Self:
        if self.ENVIRONMENT not in ("production", "staging"):
            return self
        problems: list[str] = []
        for name in ("JWT_ACCESS_SECRET", "FIELD_ENCRYPTION_KEY", "REVALIDATE_SECRET"):
            value: str = getattr(self, name)
            if len(value) < 32 or any(h in value.lower() for h in _PLACEHOLDER_HINTS):
                problems.append(f"{name} must be a random value of 32+ characters")
        if not self.COOKIE_SECURE:
            problems.append("COOKIE_SECURE must be true")
        if any(not o.startswith("https://") for o in self.CORS_ORIGINS):
            problems.append("CORS_ORIGINS must list https:// origins only")
        if self.EMAIL_PROVIDER == "console":
            problems.append("EMAIL_PROVIDER must be smtp or resend")
        if self.EMAIL_PROVIDER == "resend" and not self.EMAIL_API_KEY:
            problems.append("EMAIL_API_KEY is required for resend")
        if self.MEDIA_PROVIDER == "cloudinary" and not self.CLOUDINARY_API_SECRET:
            problems.append("CLOUDINARY_* is required when MEDIA_PROVIDER=cloudinary")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
