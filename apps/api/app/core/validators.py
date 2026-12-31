"""Reusable validated string types for admin-entered content."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

_HTTP = re.compile(r"^https?://[^\s<>\"']+$", re.IGNORECASE)
# One leading slash (never //host, which browsers treat as another site) or an #anchor.
_RELATIVE = re.compile(r"^(/(?![/\\])[^\s<>\"'\\]*|#[\w-]*)$")


def _safe_url(value: str) -> str:
    value = value.strip()
    if value and not _HTTP.match(value) and not _RELATIVE.match(value):
        raise ValueError("Enter a link starting with https:// or /")
    return value


# Blocks javascript:, data: and protocol-relative URLs from ever reaching an href/src.
SafeUrl = Annotated[str, StringConstraints(max_length=2000), AfterValidator(_safe_url)]
SlotTime = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
MonthKey = Annotated[str, StringConstraints(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]
