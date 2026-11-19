"""Auth router – login, MFA, refresh, logout, password reset."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.rate_limit import rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])
_login_limiter = rate_limit("5 per minute")


@router.post("/login")
async def login(request: Request, _: None = Depends(_login_limiter)) -> dict:
    # TODO: Implement in feat/t2-auth
    return {"message": "Not implemented yet"}


@router.post("/mfa")
async def mfa_verify() -> dict:
    return {"message": "Not implemented yet"}


@router.post("/refresh")
async def refresh_token() -> dict:
    return {"message": "Not implemented yet"}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout() -> None:
    pass


@router.post("/password-reset/request")
async def request_password_reset() -> dict:
    return {"message": "Not implemented yet"}


@router.post("/password-reset/confirm")
async def confirm_password_reset() -> dict:
    return {"message": "Not implemented yet"}

