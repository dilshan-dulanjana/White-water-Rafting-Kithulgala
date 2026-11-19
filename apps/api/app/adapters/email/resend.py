"""
Resend email adapter.
https://resend.com/docs/api-reference/emails/send-email
"""
from __future__ import annotations

import logging

import httpx

from app.adapters.ports import EmailMessage, EmailPort
from app.core.config import settings

logger = logging.getLogger(__name__)

_RESEND_API_URL = "https://api.resend.com/emails"


class ResendEmailAdapter(EmailPort):
    async def send(self, message: EmailMessage) -> None:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                _RESEND_API_URL,
                headers={"Authorization": f"Bearer {settings.EMAIL_API_KEY}"},
                json={
                    "from": settings.EMAIL_FROM,
                    "to": [message.to],
                    "subject": message.subject,
                    "html": message.html,
                    "text": message.text or None,
                },
            )
        if resp.status_code not in (200, 201):
            logger.error("Resend error %s: %s", resp.status_code, resp.text)
            raise RuntimeError(f"Email delivery failed: {resp.status_code}")

