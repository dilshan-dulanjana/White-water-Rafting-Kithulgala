"""
Email adapter factory – selects the right implementation from EMAIL_PROVIDER env var.
"""
from __future__ import annotations

from app.adapters.ports import EmailPort
from app.core.config import settings


def get_email_adapter() -> EmailPort:
    provider = settings.EMAIL_PROVIDER.lower()
    if provider == "resend":
        from app.adapters.email.resend import ResendEmailAdapter
        return ResendEmailAdapter()
    if provider == "ses":
        # Placeholder – SES adapter follows the same interface
        raise NotImplementedError("SES adapter not yet implemented")
    # Default: console (development)
    from app.adapters.email.console import ConsoleEmailAdapter
    return ConsoleEmailAdapter()

