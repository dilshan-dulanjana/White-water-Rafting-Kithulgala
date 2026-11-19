"""
Cloudinary media adapter – signs browser uploads and can delete assets.
"""
from __future__ import annotations

import hashlib
import time

from app.adapters.ports import MediaPort, SignedUploadParams
from app.core.config import settings


class CloudinaryMediaAdapter(MediaPort):
    def sign_upload(self, folder: str) -> SignedUploadParams:
        """
        Returns signed parameters so the browser can upload directly to Cloudinary.
        This keeps the API secret on the server – the browser never sees it.
        """
        ts = int(time.time())
        params_to_sign = f"folder={folder}&timestamp={ts}{settings.CLOUDINARY_API_SECRET}"
        signature = hashlib.sha1(params_to_sign.encode()).hexdigest()  # noqa: S324 – Cloudinary requires SHA1
        return SignedUploadParams(
            signature=signature,
            timestamp=ts,
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            folder=folder,
        )

    async def delete(self, cloudinary_id: str) -> None:
        import httpx

        ts = int(time.time())
        params_to_sign = f"public_id={cloudinary_id}&timestamp={ts}{settings.CLOUDINARY_API_SECRET}"
        signature = hashlib.sha1(params_to_sign.encode()).hexdigest()  # noqa: S324

        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(
                f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/image/destroy",
                data={
                    "public_id": cloudinary_id,
                    "timestamp": str(ts),
                    "api_key": settings.CLOUDINARY_API_KEY,
                    "signature": signature,
                },
            )

