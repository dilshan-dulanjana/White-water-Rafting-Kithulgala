from __future__ import annotations

from app.adapters.media.cloudinary import CloudinaryMediaAdapter
from app.adapters.media.local import LocalMediaAdapter
from app.adapters.ports import MediaPort
from app.core.config import settings


def get_media_adapter() -> MediaPort:
    return LocalMediaAdapter() if settings.MEDIA_PROVIDER == "local" else CloudinaryMediaAdapter()


def adapter_for(provider_id: str) -> MediaPort:
    """Delete from where the image actually lives, even after switching providers."""
    return LocalMediaAdapter() if provider_id.startswith("local:") else CloudinaryMediaAdapter()
