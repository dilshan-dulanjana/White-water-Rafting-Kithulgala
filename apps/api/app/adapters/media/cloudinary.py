"""Cloudinary adapter (CDN delivery and off-server storage)."""

from __future__ import annotations

import hashlib
import time

import httpx

from app.adapters.ports import MediaPort, StoredImage
from app.core.config import settings
from app.core.errors import AppError


def _signed(params: dict[str, str]) -> dict[str, str]:
    params = {**params, "timestamp": str(int(time.time()))}
    to_sign = "&".join(f"{k}={params[k]}" for k in sorted(params)) + settings.CLOUDINARY_API_SECRET
    # SHA-1 is what Cloudinary's API specifies for signatures.
    signature = hashlib.sha1(to_sign.encode(), usedforsecurity=False).hexdigest()
    return {**params, "api_key": settings.CLOUDINARY_API_KEY, "signature": signature}


class CloudinaryMediaAdapter(MediaPort):
    @property
    def _base(self) -> str:
        return f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/image"

    async def store(self, content: bytes, folder: str, width: int, height: int) -> StoredImage:
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self._base}/upload",
                data=_signed({"folder": f"kithulgala/{folder}"}),
                files={"file": ("upload.webp", content, "image/webp")},
            )
        if res.status_code >= 400:
            raise AppError("The photo service refused the upload. Check the Cloudinary keys.", 502)
        body = res.json()
        return StoredImage(body["secure_url"], body["public_id"], width, height, "webp")

    async def delete(self, provider_id: str) -> None:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(f"{self._base}/destroy", data=_signed({"public_id": provider_id}))
