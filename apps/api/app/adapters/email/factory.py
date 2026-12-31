from __future__ import annotations

from app.adapters.email.console import ConsoleEmailAdapter
from app.adapters.email.resend import ResendEmailAdapter
from app.adapters.email.smtp import SmtpEmailAdapter
from app.adapters.ports import EmailPort
from app.core.config import settings

_ADAPTERS: dict[str, type[EmailPort]] = {
    "console": ConsoleEmailAdapter,
    "smtp": SmtpEmailAdapter,
    "resend": ResendEmailAdapter,
}


def get_email_adapter() -> EmailPort:
    return _ADAPTERS[settings.EMAIL_PROVIDER]()
