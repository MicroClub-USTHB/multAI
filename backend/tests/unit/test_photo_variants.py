import asyncio
import io
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from PIL import Image

from app.service.photo_variants import (
    PhotoSize,
    PhotoVariantService,
    render_variants,
    variant_key,
)

ORIENTATION = 0x0112
GPS_INFO = 0x8825


def _jpeg(
    width: int, height: int, *, orientation: int | None = None, gps=False
) -> bytes:
    image = Image.new("RGB", (width, height), (200, 30, 30))
    exif = Image.Exif()
    if orientation:
        exif[ORIENTATION] = orientation
    if gps:
        exif[GPS_INFO] = {1: "N", 2: (36.0, 45.0, 0.0)}
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif.tobytes())
    return buffer.getvalue()


def _open(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def test_both_sizes_are_webp_within_their_long_edge() -> None:
    out = render_variants(_jpeg(4000, 3000))

    medium, thumb = _open(out[PhotoSize.MEDIUM]), _open(out[PhotoSize.THUMB])
    assert medium.format == thumb.format == "WEBP"
    assert medium.size == (1600, 1200)
    assert thumb.size == (480, 360)
    assert len(out[PhotoSize.THUMB]) < len(out[PhotoSize.MEDIUM])


def test_a_phone_photo_is_turned_upright() -> None:
    # Stored landscape, EXIF says "rotate 90°": the copy must be portrait.
    out = render_variants(_jpeg(4000, 3000, orientation=6))

    assert _open(out[PhotoSize.THUMB]).size == (360, 480)


def test_the_exif_block_is_dropped() -> None:
    out = render_variants(_jpeg(2000, 1500, orientation=1, gps=True))

    for data in out.values():
        assert not _open(data).getexif()


def test_a_small_photo_is_not_enlarged() -> None:
    out = render_variants(_jpeg(300, 200))

    assert _open(out[PhotoSize.MEDIUM]).size == (300, 200)
    assert _open(out[PhotoSize.THUMB]).size == (300, 200)


def test_transparency_is_kept() -> None:
    buffer = io.BytesIO()
    Image.new("RGBA", (800, 800), (0, 0, 0, 0)).save(buffer, "PNG")

    out = render_variants(buffer.getvalue())

    assert _open(out[PhotoSize.THUMB]).mode == "RGBA"


def test_a_heic_photo_is_read() -> None:
    from pillow_heif import from_pillow  # type: ignore[import-untyped]

    buffer = io.BytesIO()
    from_pillow(Image.new("RGB", (2000, 1000), (10, 120, 10))).save(buffer)

    out = render_variants(buffer.getvalue())

    assert _open(out[PhotoSize.THUMB]).size == (480, 240)


def _service() -> tuple[PhotoVariantService, MagicMock]:
    bucket = MagicMock()
    bucket.put_bytes = AsyncMock()
    bucket.open = AsyncMock()
    bucket.delete = AsyncMock()
    return PhotoVariantService(bucket), bucket


@pytest.mark.asyncio
async def test_store_uploads_both_sizes() -> None:
    service, bucket = _service()
    photo_id = uuid.uuid4()

    assert await service.store(photo_id, _jpeg(2000, 1500)) is True

    keys = {c.kwargs["object_name"] for c in bucket.put_bytes.await_args_list}
    assert keys == {
        variant_key(photo_id, PhotoSize.THUMB),
        variant_key(photo_id, PhotoSize.MEDIUM),
    }
    assert {c.kwargs["content_type"] for c in bucket.put_bytes.await_args_list} == {
        "image/webp"
    }


@pytest.mark.asyncio
async def test_store_never_raises_on_a_broken_file() -> None:
    service, bucket = _service()

    assert await service.store(uuid.uuid4(), b"not an image") is False
    bucket.put_bytes.assert_not_awaited()


@pytest.mark.asyncio
async def test_open_returns_none_when_the_photo_has_no_copy() -> None:
    service, bucket = _service()
    bucket.open.side_effect = HTTPException(404)

    assert await service.open(uuid.uuid4(), PhotoSize.THUMB) is None


@pytest.mark.asyncio
async def test_open_returns_none_when_storage_fails() -> None:
    service, bucket = _service()
    bucket.open.side_effect = ConnectionError("minio down")

    assert await service.open(uuid.uuid4(), PhotoSize.THUMB) is None


@pytest.mark.asyncio
async def test_open_original_is_never_a_variant() -> None:
    service, bucket = _service()

    assert await service.open(uuid.uuid4(), PhotoSize.ORIGINAL) is None
    bucket.open.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_removes_both_sizes_and_survives_errors() -> None:
    service, bucket = _service()
    bucket.delete.side_effect = [ConnectionError("x"), None]
    photo_id = uuid.uuid4()

    await service.delete(photo_id)

    assert {c.args[0] for c in bucket.delete.await_args_list} == {
        variant_key(photo_id, PhotoSize.THUMB),
        variant_key(photo_id, PhotoSize.MEDIUM),
    }


@pytest.mark.asyncio
async def test_store_waits_for_both_uploads_before_failing() -> None:
    service, bucket = _service()
    photo_id = uuid.uuid4()
    finished: list[str] = []

    async def put_bytes(**kwargs) -> None:  # type: ignore[no-untyped-def]
        if kwargs["object_name"] == variant_key(photo_id, PhotoSize.THUMB):
            raise ConnectionError("minio down")
        await asyncio.sleep(0.01)
        finished.append(kwargs["object_name"])

    bucket.put_bytes.side_effect = put_bytes

    assert await service.store(photo_id, _jpeg(2000, 1500)) is False
    assert finished == [variant_key(photo_id, PhotoSize.MEDIUM)]
