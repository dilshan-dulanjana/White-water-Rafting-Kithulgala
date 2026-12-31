"""Request ID, access log, Prometheus metrics, security headers and body-size cap (pure ASGI)."""

from __future__ import annotations

import logging
import re
import time
import uuid

from prometheus_client import Counter, Histogram
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_var

logger = logging.getLogger("app.access")

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)

MAX_BODY_BYTES = 12 * 1024 * 1024
_QUIET_PATHS = {"/healthz", "/readyz", "/metrics"}
_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "cross-origin",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        supplied = headers.get("x-request-id", "")
        request_id = supplied if _REQUEST_ID.match(supplied) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False
        path: str = scope["path"]

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                out = MutableHeaders(scope=message)
                out["X-Request-ID"] = request_id
                for key, value in _SECURITY_HEADERS.items():
                    out.setdefault(key, value)
                if path.startswith("/api/") and "docs" not in path:
                    out.setdefault("Cache-Control", "no-store")
            await send(message)

        received = 0

        async def receive_wrapper() -> Message:
            """Counts real bytes, so a chunked upload without Content-Length is capped too."""
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_BODY_BYTES:
                    raise BodyTooLargeError
            return message

        try:
            length = headers.get("content-length", "0")
            if length.isdigit() and int(length) > MAX_BODY_BYTES:
                raise BodyTooLargeError
            await self.app(scope, receive_wrapper, send_wrapper)
        except BodyTooLargeError:
            if not response_started:
                response = JSONResponse(
                    {"detail": "Upload is too large (12 MB maximum)", "request_id": request_id}, 413
                )
                await response(scope, receive, send_wrapper)
        except Exception:
            logger.exception("Unhandled error on %s %s", scope["method"], path)
            if response_started:
                raise
            response = JSONResponse(
                {"detail": "Something went wrong on our side. Try again.", "request_id": request_id}, 500
            )
            await response(scope, receive, send_wrapper)
        finally:
            elapsed = time.perf_counter() - started
            route = _route_template(scope)
            REQUESTS.labels(scope["method"], route, str(status_code)).inc()
            LATENCY.labels(scope["method"], route).observe(elapsed)
            if path not in _QUIET_PATHS:
                client = scope.get("client")
                logger.info(
                    "%s %s %s",
                    scope["method"],
                    path,
                    status_code,
                    extra={
                        "method": scope["method"],
                        "path": path,
                        "status": status_code,
                        "duration_ms": round(elapsed * 1000, 1),
                        "client_ip": client[0] if client else "",
                    },
                )
            request_id_var.reset(token)


def _route_template(scope: Scope) -> str:
    """'/api/v1/packages/{slug}' instead of the raw path, so metric cardinality stays bounded."""
    if scope.get("route") is None:
        return "unmatched"
    template: str = scope["path"]
    for name, value in scope.get("path_params", {}).items():
        template = template.replace(f"/{value}", f"/{{{name}}}", 1)
    return template


class BodyTooLargeError(Exception):
    pass
