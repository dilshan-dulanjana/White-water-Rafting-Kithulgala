"""SMTP adapter: Mailpit in development, any provider (SES, Brevo, Gmail) in production."""

from __future__ import annotations

import asyncio
import smtplib
import ssl
from email.message import EmailMessage as MimeMessage

from app.adapters.ports import EmailMessage, EmailPort
from app.core.config import settings


class SmtpEmailAdapter(EmailPort):
    async def send(self, message: EmailMessage) -> None:
        await asyncio.to_thread(self._send, message)

    @staticmethod
    def _send(message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"], mime["To"], mime["Subject"] = settings.EMAIL_FROM, message.to, message.subject
        mime.set_content(message.text)
        mime.add_alternative(message.html, subtype="html")
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            if settings.SMTP_STARTTLS:
                smtp.starttls(context=ssl.create_default_context())
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(mime)
