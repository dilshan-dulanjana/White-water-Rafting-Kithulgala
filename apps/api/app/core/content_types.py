"""Input types shared by activities, packages and events."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.validators import SafeUrl


class ImageIn(BaseModel):
    url: SafeUrl = Field(min_length=1)
    alt: str = Field(default="", max_length=200)


Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
