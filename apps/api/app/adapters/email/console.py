"""
Console email adapter – used in development.
Prints email content to stdout instead of sending it.
"""
from __future__ import annotations

import logging

from app.adapters.ports import EmailMessage, EmailPort

logger = logging.getLogger(__name__)


class ConsoleEmailAdapter(EmailPort):
    async def send(self, message: EmailMessage) -> None:
        logger.info(
            "[CONSOLE EMAIL]\n  To: %s\n  Subject: %s\n\n%s",
            message.to,
            message.subject,
            message.text or message.html,
        )

