"""Zips of a member's photos.

- `event_zip`: every photo the member can see in one event ("Download all").
- `backup_zip`: every photo the member is in, plus `backup.json` with their
  favourites, albums and settings. Restoring only needs that file: the photos
  are still on the server, so the PWA reads `backup.json` from the zip on the
  phone and sends it to `restore`.

Zips are written to a temporary file (photos are stored, not deflated: JPEGs
don't shrink) so they are sent with a Content-Length and the app can show
progress. The caller deletes the file once sent.
"""

from __future__ import annotations

import asyncio
import json
import re
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from app.core.exceptions import AppException
from app.core.logger import logger

# One archive holds at most this many photos (a phone has to store it).
MAX_PHOTOS = 1000
BACKUP_VERSION = 1
MANIFEST_NAME = "backup.json"

EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/heic": "heic",
    "image/heif": "heif",
}


@dataclass
class ArchivePhoto:
    id: uuid.UUID
    folder: str
    taken: datetime


def safe_name(text: str) -> str:
    cleaned = re.sub(r"[^\w\- ]+", "", text, flags=re.UNICODE).strip()
    return re.sub(r"\s+", " ", cleaned)[:60] or "Event"


def photo_path(photo: ArchivePhoto, content_type: str) -> str:
    ext = EXTENSIONS.get(content_type.split(";")[0].strip().lower(), "jpg")
    return f"{photo.folder}/multai-{photo.taken:%Y-%m-%d}-{str(photo.id)[:8]}.{ext}"


async def write_zip(
    photos: list[ArchivePhoto],
    read: Callable[[uuid.UUID], Awaitable[tuple[bytes, str, str]]],
    *,
    manifest: dict[str, Any] | None = None,
) -> tuple[str, int]:
    """Writes the zip to a temporary file. Returns (path, photos written).
    A photo that can't be read is skipped and listed in the manifest."""
    if len(photos) > MAX_PHOTOS:
        raise AppException.bad_request(
            f"An archive holds up to {MAX_PHOTOS} photos. Download events one by one."
        )
    handle = tempfile.NamedTemporaryFile(prefix="multai-", suffix=".zip", delete=False)
    handle.close()
    written = 0
    missing: list[str] = []
    try:
        with zipfile.ZipFile(handle.name, "w", compression=zipfile.ZIP_STORED) as archive:
            for photo in photos:
                try:
                    data, _name, content_type = await read(photo.id)
                except Exception as exc:
                    logger.warning("Archive: photo %s skipped: %s", photo.id, exc)
                    missing.append(str(photo.id))
                    continue
                path = photo_path(photo, content_type)
                await asyncio.to_thread(archive.writestr, path, data)
                written += 1
            if manifest is not None:
                body = {**manifest, "missing_photo_ids": missing}
                archive.writestr(MANIFEST_NAME, json.dumps(body, indent=2, default=str))
    except Exception:
        import os

        os.unlink(handle.name)
        raise
    return handle.name, written


def new_manifest(*, user_id: uuid.UUID, email: str) -> dict[str, Any]:
    return {
        "app": "multai",
        "version": BACKUP_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "user_id": str(user_id),
        "email": email,
    }
