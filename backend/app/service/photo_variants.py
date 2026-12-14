"""Smaller copies of each photo, made once, so screens stop downloading originals.

A gallery grid needs a few hundred pixels per photo, not a 4 MB original.
When the photo worker analyses a photo it also renders:

- ``thumb``: 480 px on the long edge, for grids (tens of KB);
- ``medium``: 1600 px, for viewing one photo (a few hundred KB).

Both are WebP, turned upright from the EXIF orientation and written without
the EXIF block (it can hold the GPS position). They are stored next to the
originals in the images bucket, under ``variants/<photo_id>/``, and kept when
the storage cleaner removes an original already synced to Drive. A photo
without them (older, or one whose rendering failed) is served as the
original, so nothing depends on them existing.
"""

from __future__ import annotations

import asyncio
import io
from enum import Enum
from uuid import UUID

from fastapi import HTTPException
from PIL import Image, ImageOps

from app.core.logger import logger
from app.infra.minio import IMAGES_BUCKET_NAME, Bucket


class PhotoSize(str, Enum):
    THUMB = "thumb"
    MEDIUM = "medium"
    ORIGINAL = "original"


# Long edge in pixels, and WebP quality, of each stored variant. Largest
# first: each one is shrunk from the previous, which is faster than from the
# original.
VARIANTS: tuple[tuple[PhotoSize, int, int], ...] = (
    (PhotoSize.MEDIUM, 1600, 82),
    (PhotoSize.THUMB, 480, 75),
)
VARIANT_CONTENT_TYPE = "image/webp"

_heif_registered = False


def _register_heif() -> None:
    global _heif_registered
    if not _heif_registered:
        from pillow_heif import register_heif_opener  # type: ignore[import-untyped]

        register_heif_opener()
        _heif_registered = True


def variant_key(photo_id: UUID, size: PhotoSize) -> str:
    return f"variants/{photo_id}/{size.value}.webp"


def variant_filename(photo_id: UUID, size: PhotoSize) -> str:
    return f"{photo_id}-{size.value}.webp"


def render_variants(original: bytes) -> dict[PhotoSize, bytes]:
    """WebP bytes of every variant. CPU-bound: run it in a thread."""
    _register_heif()
    largest = VARIANTS[0][1]
    with Image.open(io.BytesIO(original)) as opened:
        # JPEG only: decode straight at a reduced scale (never below the
        # largest variant), several times faster than a full decode.
        opened.draft("RGB", (largest, largest))
        image = ImageOps.exif_transpose(opened)
        has_alpha = "A" in image.getbands() or "transparency" in image.info
        image = image.convert("RGBA" if has_alpha else "RGB")
        icc_profile = opened.info.get("icc_profile")

    rendered: dict[PhotoSize, bytes] = {}
    for size, long_edge, quality in VARIANTS:
        image.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        # No exif= argument: the EXIF block (GPS position included) is dropped.
        image.save(
            buffer,
            "WEBP",
            quality=quality,
            method=4,
            icc_profile=icc_profile,
        )
        rendered[size] = buffer.getvalue()
    return rendered


class PhotoVariantService:
    def __init__(self, bucket: Bucket | None = None) -> None:
        self._bucket = bucket

    @property
    def bucket(self) -> Bucket:
        if self._bucket is None:
            self._bucket = Bucket(IMAGES_BUCKET_NAME, "")
        return self._bucket

    async def store(self, photo_id: UUID, original: bytes) -> bool:
        """Render and upload the variants. Never raises: a photo without them
        is still served, as its original."""
        try:
            rendered = await asyncio.to_thread(render_variants, original)
            results = await asyncio.gather(
                *(
                    self.bucket.put_bytes(
                        data=data,
                        object_name=variant_key(photo_id, size),
                        content_type=VARIANT_CONTENT_TYPE,
                        filename=variant_filename(photo_id, size),
                    )
                    for size, data in rendered.items()
                ),
                return_exceptions=True,
            )
            failures = [result for result in results if isinstance(result, BaseException)]
            if failures:
                logger.warning(
                    "Could not upload %d of %d copies of photo %s: %s",
                    len(failures),
                    len(results),
                    photo_id,
                    failures[0],
                )
                return False
        except Exception as exc:
            logger.warning(
                "Could not make smaller copies of photo %s: %s", photo_id, exc
            )
            return False
        return True

    async def read(self, photo_id: UUID, size: PhotoSize) -> bytes | None:
        """The stored variant, or None when there is none to serve."""
        if size is PhotoSize.ORIGINAL:
            return None
        try:
            data, _, _ = await self.bucket.get(variant_key(photo_id, size))
        except HTTPException as exc:
            if exc.status_code == 404:
                return None  # not made for this photo
            logger.warning(
                "Could not read the %s of photo %s: %s", size.value, photo_id, exc
            )
            return None
        except Exception as exc:
            logger.warning(
                "Could not read the %s of photo %s: %s", size.value, photo_id, exc
            )
            return None
        return data

    async def delete(self, photo_id: UUID) -> None:
        for size, _, _ in VARIANTS:
            try:
                await self.bucket.delete(variant_key(photo_id, size))
            except Exception as exc:
                logger.warning(
                    "Could not delete the %s of photo %s: %s", size.value, photo_id, exc
                )
