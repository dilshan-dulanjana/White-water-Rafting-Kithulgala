"""
Kithulgala Rafting API – application factory.
Mounts all routers, sets up middleware, and manages the DB lifecycle.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.errors import install_exception_handlers
from app.core.logging import configure_logging
from app.db.init import init_beanie_db

# ── Routers (public) ─────────────────────────────────────────────────────────
from app.modules.auth.router import router as auth_router
from app.modules.customers.auth_router import router as customer_auth_router
from app.modules.activities.router import router as activities_router
from app.modules.packages.router import router as packages_router
from app.modules.categories.router import router as categories_router
from app.modules.availability.router import router as availability_router
from app.modules.bookings.router import router as bookings_router
from app.modules.events.router import router as events_router
from app.modules.media.router import router as media_router
from app.modules.videos.router import router as videos_router
from app.modules.content.router import router as content_router
from app.modules.settings.router import router as site_settings_router

# ── Routers (admin) ───────────────────────────────────────────────────────────
from app.modules.auth.admin_router import router as admin_auth_router
from app.modules.activities.admin_router import router as admin_activities_router
from app.modules.packages.admin_router import router as admin_packages_router
from app.modules.categories.admin_router import router as admin_categories_router
from app.modules.availability.admin_router import router as admin_availability_router
from app.modules.bookings.admin_router import router as admin_bookings_router
from app.modules.events.admin_router import router as admin_events_router
from app.modules.media.admin_router import router as admin_media_router
from app.modules.videos.admin_router import router as admin_videos_router
from app.modules.content.admin_router import router as admin_content_router
from app.modules.settings.admin_router import router as admin_site_settings_router
from app.modules.users.admin_router import router as admin_users_router
from app.modules.customers.admin_router import router as admin_customers_router
from app.modules.reports.admin_router import router as admin_reports_router
from app.modules.audit.admin_router import router as admin_audit_router

# ── Webhooks ─────────────────────────────────────────────────────────────────
from app.modules.notifier.webhooks_router import router as webhooks_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Start-up: connect DB.  Shut-down: close connections."""
    configure_logging()
    await init_beanie_db()
    yield
    # Motor closes its own pool when the event loop ends.


def create_app() -> FastAPI:
    app = FastAPI(
        title="Kithulgala Rafting API",
        version="1.0.0",
        docs_url="/api/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url="/api/redoc" if settings.ENVIRONMENT != "production" else None,
        openapi_url="/api/openapi.json" if settings.ENVIRONMENT != "production" else None,
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(o) for o in settings.CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Exception handlers ────────────────────────────────────────────────────
    install_exception_handlers(app)

    # ── Public API routes ─────────────────────────────────────────────────────
    PREFIX = "/api/v1"
    app.include_router(auth_router, prefix=PREFIX)
    app.include_router(customer_auth_router, prefix=PREFIX)
    app.include_router(activities_router, prefix=PREFIX)
    app.include_router(packages_router, prefix=PREFIX)
    app.include_router(categories_router, prefix=PREFIX)
    app.include_router(availability_router, prefix=PREFIX)
    app.include_router(bookings_router, prefix=PREFIX)
    app.include_router(events_router, prefix=PREFIX)
    app.include_router(media_router, prefix=PREFIX)
    app.include_router(videos_router, prefix=PREFIX)
    app.include_router(content_router, prefix=PREFIX)
    app.include_router(site_settings_router, prefix=PREFIX)

    # ── Admin API routes ──────────────────────────────────────────────────────
    ADMIN_PREFIX = "/api/v1/admin"
    app.include_router(admin_auth_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_activities_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_packages_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_categories_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_availability_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_bookings_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_events_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_media_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_videos_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_content_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_site_settings_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_users_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_customers_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_reports_router, prefix=ADMIN_PREFIX)
    app.include_router(admin_audit_router, prefix=ADMIN_PREFIX)

    # ── Webhooks ──────────────────────────────────────────────────────────────
    app.include_router(webhooks_router, prefix=PREFIX)

    # ── Health endpoints ──────────────────────────────────────────────────────
    @app.get("/healthz", tags=["health"], summary="Liveness probe")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"], summary="Readiness probe")
    async def readyz() -> dict[str, str]:
        from fastapi import HTTPException
        from app.db.init import _client

        if _client is None:
            raise HTTPException(status_code=503, detail="Database not initialised")
        try:
            await _client.admin.command("ping")
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail="Database unavailable") from exc
        return {"status": "ok"}

    return app


app = create_app()

