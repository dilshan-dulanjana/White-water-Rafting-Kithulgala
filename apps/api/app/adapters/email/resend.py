"""Resend HTTP API adapter (https://resend.com/docs)."""

from __future__ import annotations

import httpx

from app.adapters.ports import EmailMessage, EmailPort
from app.core.config import settings


class ResendEmailAdapter(EmailPort):
    async def send(self, message: EmailMessage) -> None:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.EMAIL_API_KEY}"},
                json={
                    "from": settings.EMAIL_FROM,
                    "to": [message.to],
                    "subject": message.subject,
                    "html": message.html,
                    "text": message.text,
                },
            )
        if res.status_code >= 400:
            # Status only: the response can repeat the recipient's address. Celery retries.
            raise RuntimeError(f"Resend refused the email ({res.status_code})")
