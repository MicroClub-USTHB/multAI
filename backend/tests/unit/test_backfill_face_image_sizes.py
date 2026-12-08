"""Photos analysed before the worker recorded the image size get it added, and
one that cannot be read does not stop the others."""

import uuid
from io import BytesIO
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from PIL import Image

from app.tasks.backfill_face_image_sizes import BackfillResult, backfill

EXIF_ORIENTATION = 0x0112


def _sideways_jpeg() -> bytes:
    """Stored 300x200, displayed 200x300."""
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 6
    out = BytesIO()
    Image.new("RGB", (300, 200)).save(out, format="JPEG", exif=exif)
    return out.getvalue()


@pytest.mark.asyncio
async def test_records_the_upright_size_and_skips_what_it_cannot_read() -> None:
    gone, broken, good = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async def read(photo_id: UUID) -> bytes:
        if photo_id == gone:
            raise FileNotFoundError("neither in storage nor in Drive")
        return b"junk" if photo_id == broken else _sideways_jpeg()

    save = AsyncMock()

    result = await backfill([gone, broken, good], read=read, save=save)

    assert result == BackfillResult(updated=1, failed=2)
    save.assert_awaited_once_with(good, 200, 300)
