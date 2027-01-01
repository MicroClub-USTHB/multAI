"""What the staged upload storage says a stored file is.

A direct upload's stored type is only what its uploader declared on the PUT, so
the storage service reads the bytes."""

import pytest

from app.infra.minio import ObjectStream
from app.service.staged_upload_storage import StagedUploadStorageService
from tests.asgi_body import stream_of

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 64
HEIC = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64
HTML = b"<!doctype html><script>alert(1)</script>"
GIF = b"GIF89a" + b"\x00" * 64


class _Bucket:
    """Holds one object, like the bucket would after a presigned PUT."""

    def __init__(self, data: bytes, content_type: str) -> None:
        self.data = data
        self.content_type = content_type
        self.lengths: list[int] = []

    async def get(self, object_name: str, *, length: int = 0) -> tuple[bytes, str, str]:
        self.lengths.append(length)
        data = self.data[:length] if length else self.data
        return data, "a.jpg", self.content_type

    async def open(self, object_name: str) -> ObjectStream:
        return stream_of(self.data, "a.jpg", self.content_type)


def _storage(data: bytes, content_type: str) -> StagedUploadStorageService:
    storage = StagedUploadStorageService()
    storage.bucket = _Bucket(data, content_type)  # type: ignore[assignment]
    return storage


@pytest.mark.parametrize(
    ("data", "content_type", "expected"),
    [
        (JPEG, "image/jpeg", "image/jpeg"),
        (PNG, "IMAGE/PNG; charset=binary", "image/png"),
        (WEBP, "image/webp", "image/webp"),
        (HEIC, "image/heic", "image/heic"),
        # The type read from the bytes wins over a photo type that does not match.
        (PNG, "image/jpeg", "image/png"),
    ],
)
async def test_photo_type_is_read_from_the_bytes(data, content_type, expected):
    assert await _storage(data, content_type).photo_type("staging/k") == expected


@pytest.mark.parametrize(
    ("data", "content_type"),
    [
        # Not a photo, whatever type the uploader declared.
        (HTML, "image/jpeg"),
        (HTML, "image/png"),
        (b"", "image/jpeg"),
        (GIF, "image/png"),
        # A photo, stored under a type that is not one.
        (JPEG, "text/html"),
        (JPEG, "image/svg+xml"),
        (JPEG, "application/octet-stream"),
        (JPEG, ""),
    ],
)
async def test_photo_type_is_none_for_anything_else(data, content_type):
    assert await _storage(data, content_type).photo_type("staging/k") is None


async def test_photo_type_reads_only_the_start_of_the_file():
    storage = _storage(JPEG + b"\x00" * 100_000, "image/jpeg")

    assert await storage.photo_type("staging/k") == "image/jpeg"
    assert storage.bucket.lengths == [8192]  # type: ignore[attr-defined]


async def test_preview_of_a_photo_keeps_its_type():
    preview = await _storage(PNG, "image/png").get_preview("staging/k")

    assert preview.content_type == "image/png"
    assert b"".join([chunk async for chunk in preview.chunks()]) == PNG


async def test_preview_does_not_call_other_bytes_a_photo():
    """A confirmed upload overwritten with HTML, still declared as a photo."""
    preview = await _storage(HTML, "image/png").get_preview("staging/k")

    assert preview.content_type == "application/octet-stream"
