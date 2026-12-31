"""Application factory: middleware, routers, health and metrics."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import settings
from app.core.errors import install_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db import init as db
from app.modules.activities import admin_router as admin_activities
from app.modules.activities import router as activities
from app.modules.audit import admin_router as admin_audit
from app.modules.auth import admin_router as admin_me
from app.modules.auth import router as auth
from app.modules.availability import admin_router as admin_availability
from app.modules.availability import router as availability
from app.modules.bookings import admin_router as admin_bookings
from app.modules.bookings import router as bookings
from app.modules.content import admin_router as admin_content
from app.modules.content import router as content
from app.modules.customers import admin_router as admin_customers
from app.modules.customers import auth_router as customer_auth
from app.modules.events import admin_router as admin_events
from app.modules.events import router as events
from app.modules.media import admin_router as admin_media
from app.modules.media import router as media
from app.modules.packages import admin_router as admin_packages
from app.modules.packages import router as packages
from app.modules.reports import admin_router as admin_reports
from app.modules.settings import admin_router as admin_settings
from app.modules.settings import router as site_settings
from app.modules.users import admin_router as admin_users
from app.modules.videos import admin_router as admin_videos
from app.modules.videos import router as videos

PUBLIC = (
    auth,
    customer_auth,
    activities,
    packages,
    availability,
    bookings,
    events,
    media,
    videos,
    content,
    site_settings,
)
ADMIN = (
    admin_me,
    admin_activities,
    admin_packages,
    admin_availability,
    admin_bookings,
    admin_events,
    admin_media,
    admin_videos,
    admin_content,
    admin_settings,
    admin_users,
    admin_customers,
    admin_reports,
    admin_audit,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    await db.connect()
    yield
    await db.disconnect()


def create_app() -> FastAPI:
    docs = settings.ENVIRONMENT not in ("production", "staging")
    app = FastAPI(
        title="Kithulgala Rafting API",
        version="1.0.0",
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
        lifespan=lifespan,
    )
    # Added first = runs inside; the request context wraps everything, CORS failures included.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    install_exception_handlers(app)

    for module in PUBLIC:
        app.include_router(module.router, prefix="/api/v1")
    for module in ADMIN:
        app.include_router(module.router, prefix="/api/v1/admin")
    app.include_router(media.files_router)

    @app.get("/healthz", tags=["ops"], summary="Liveness: the process is up")
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "release": settings.RELEASE}

    @app.get("/readyz", tags=["ops"], summary="Readiness: the database answers")
    async def readyz() -> JSONResponse:
        ready = await db.ping()
        return JSONResponse({"status": "ok" if ready else "unavailable"}, 200 if ready else 503)

    # Scraped over the private Docker network; the reverse proxy never exposes it.
    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
