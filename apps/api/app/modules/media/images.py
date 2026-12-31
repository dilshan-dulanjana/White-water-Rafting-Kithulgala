"""Uploaded image clean-up. The file is decoded and re-encoded, so whatever the client claimed
it was, what we store is a plain WebP: no scripts, no GPS position, no 20 MB originals."""

from __future__ import annotations

import io

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import AppError

MAX_SIDE = 2400
_MAX_PIXELS = 60_000_000  # refuses decompression bombs before decoding
_FORMATS = ("JPEG", "PNG", "WEBP", "AVIF")


def normalise(content: bytes) -> tuple[bytes, int, int]:
    try:
        with Image.open(io.BytesIO(content), formats=_FORMATS) as source:
            if source.width * source.height > _MAX_PIXELS:
                raise AppError("This photo is too large. Use one under 60 megapixels.")
            image = ImageOps.exif_transpose(source)  # apply phone rotation before dropping EXIF
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
            out = io.BytesIO()
            image.save(out, "WEBP", quality=82, method=4)
            return out.getvalue(), image.width, image.height
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise AppError("Upload a JPEG, PNG, WebP or AVIF photo") from exc
