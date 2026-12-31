"""Stores uploads on a Docker volume. Good for one server; use Cloudinary beyond that."""

from __future__ import annotations

import asyncio
import re
import uuid
from pathlib import Path

from app.adapters.ports import MediaPort, StoredImage
from app.core.config import settings

FILE_NAME = re.compile(r"^[0-9a-f]{32}\.webp$")


def local_path(name: str) -> Path | None:
    """Only names we generated resolve, so path traversal is impossible."""
    return Path(settings.MEDIA_LOCAL_DIR) / name if FILE_NAME.fullmatch(name) else None


class LocalMediaAdapter(MediaPort):
    async def store(self, content: bytes, folder: str, width: int, height: int) -> StoredImage:
        name = f"{uuid.uuid4().hex}.webp"

        def write() -> None:
            directory = Path(settings.MEDIA_LOCAL_DIR)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / name).write_bytes(content)

        await asyncio.to_thread(write)
        # Relative URL: the public site serves /uploads/* by proxying to this API.
        return StoredImage(f"/uploads/{name}", f"local:{name}", width, height, "webp")

    async def delete(self, provider_id: str) -> None:
        path = local_path(provider_id.removeprefix("local:"))
        if path:
            await asyncio.to_thread(path.unlink, True)
