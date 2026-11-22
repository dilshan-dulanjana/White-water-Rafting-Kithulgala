"""
Typed settings loaded from environment variables (and .env file in development).
The app crashes at start-up if any required variable is missing – this is intentional.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── App / SEO ─────────────────────────────────────────────────────────────
    ENVIRONMENT: str = "development"
    SITE_URL: str = "http://localhost:3000"
    SITE_NAME: str = "Kithulgala Rafting"
    SITE_DEFAULT_TITLE: str = "Kithulgala White Water Rafting Adventures"
    SITE_DEFAULT_DESCRIPTION: str = ""
    SITE_DEFAULT_KEYWORDS: str = "rafting sri lanka,kithulgala rafting,adventure sri lanka"
    SITE_OG_IMAGE: str = ""
    DEFAULT_LOCALE: str = "en"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, v: str | list[str]) -> list[str]:
        """Accept comma-separated string or list."""
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # ── MongoDB ───────────────────────────────────────────────────────────────
    MONGODB_URI: str
    MONGODB_DB_NAME: str = "kithulgala"

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL: str

    # ── Auth / crypto ─────────────────────────────────────────────────────────
    JWT_ACCESS_SECRET: str
    JWT_REFRESH_SECRET: str
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 14
    OTP_PEPPER: str
    FIELD_ENCRYPTION_KEY: str  # 32-byte hex or base64
    COOKIE_DOMAIN: str = ""
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # ── Cloudinary ────────────────────────────────────────────────────────────
    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY: str
    CLOUDINARY_API_SECRET: str

    # ── YouTube ───────────────────────────────────────────────────────────────
    YOUTUBE_API_KEY: str = ""

    # ── Email adapter ─────────────────────────────────────────────────────────
    EMAIL_PROVIDER: str = "console"  # console | resend | ses
    EMAIL_API_KEY: str = ""
    EMAIL_FROM: str = ""

    # ── WhatsApp Cloud API ────────────────────────────────────────────────────
    WHATSAPP_PHONE_NUMBER: str = ""
    WHATSAPP_PHONE_ID: str = ""
    WHATSAPP_CLOUD_API_TOKEN: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""

    # ── Cloudflare Turnstile ──────────────────────────────────────────────────
    TURNSTILE_SECRET_KEY: str = ""

    # ── Next.js ISR revalidation ──────────────────────────────────────────────
    REVALIDATE_SECRET: str
    WEB_INTERNAL_URL: str = "http://web:3000"
    WEB_REVALIDATE_URL: str = ""

    # ── Analytics ─────────────────────────────────────────────────────────────
    GA_MEASUREMENT_ID: str = ""
    GSC_VERIFICATION: str = ""
    META_PIXEL_ID: str = ""

    # ── Phase 2 feature flags (keep disabled) ─────────────────────────────────
    PAYMENT_PROVIDER: str = "none"
    AI_ENABLED: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# Module-level singleton – import this everywhere.
settings: Settings = get_settings()

