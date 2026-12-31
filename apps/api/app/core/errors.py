"""Domain errors and handlers. Every error body is {"detail": "human readable", "request_id": ...}."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class UnauthorizedError(AppError):
    status_code = 401


class ForbiddenError(AppError):
    status_code = 403


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class UnprocessableError(AppError):
    status_code = 422


class RateLimitError(AppError):
    status_code = 429

    def __init__(self, message: str = "Too many attempts. Wait a minute and try again.") -> None:
        super().__init__(message)


def _body(request: Request, detail: str, **extra: Any) -> dict[str, Any]:
    return {"detail": detail, "request_id": getattr(request.state, "request_id", None), **extra}


def _validation_response(request: Request, errors: Sequence[Any]) -> JSONResponse:
    # Never echo the submitted `input` back: it may be a password.
    fields = [
        {
            "field": ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path")),
            "message": str(e["msg"]).removeprefix("Value error, "),
        }
        for e in errors
    ]
    first = fields[0] if fields else {"field": "", "message": "Invalid input"}
    detail = f"{first['field']}: {first['message']}" if first["field"] else first["message"]
    return JSONResponse(status_code=422, content=_body(request, detail, errors=fields))


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_body(request, exc.message))

    @app.exception_handler(RequestValidationError)
    async def _request_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _validation_response(request, exc.errors())

    @app.exception_handler(ValidationError)
    async def _model_validation(request: Request, exc: ValidationError) -> JSONResponse:
        return _validation_response(request, exc.errors())
