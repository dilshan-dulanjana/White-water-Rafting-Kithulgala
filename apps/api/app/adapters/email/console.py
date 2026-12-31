"""Development adapter: logs that an email would be sent. The body is only shown at DEBUG,
because it can contain a password-reset link."""

from __future__ import annotations

import logging

from app.adapters.ports import EmailMessage, EmailPort

logger = logging.getLogger(__name__)


class ConsoleEmailAdapter(EmailPort):
    async def send(self, message: EmailMessage) -> None:
        logger.info("[email not sent: console provider] %s", message.subject)
        logger.debug("%s", message.text)
