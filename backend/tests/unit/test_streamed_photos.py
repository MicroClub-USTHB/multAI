"""Stored photos are sent piece by piece: a client that reads slowly must not
make the API hold the whole file."""

import hashlib
import io
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.stored_photo_response import stored_photo_response
from app.infra.minio import STREAM_CHUNK_SIZE, ObjectStream
from app.router.mobile.auth import get_avatar_image
from app.router.staff.uploads import preview_upload_request_photo
from app.service.user_photo import UserPhotoService
from tests.asgi_body import body_of, sent_chunks

PHOTO = bytes(range(256)) * 2048  # 512 KB


class _File(io.BytesIO):
    reads = 0

    def read(self, size: int | None = -1) -> bytes:
        self.reads += 1
        return super().read(size)


def _stream(file: io.BytesIO, etag: str = "abc") -> ObjectStream:
    return ObjectStream.from_file(
        file,
        size=len(PHOTO),
        content_type="image/jpeg",
        filename="p.jpg",
        etag=etag,
    )


async def test_a_photo_is_sent_in_pieces_with_its_length() -> None:
    file = _File(PHOTO)

    res = stored_photo_response(_stream(file))
    assert file.reads == 0  # nothing is read before it can be sent
    assert res.headers["content-length"] == str(len(PHOTO))
    chunks = await sent_chunks(res)

    assert b"".join(chunks) == PHOTO
    assert max(map(len, chunks)) <= STREAM_CHUNK_SIZE
    assert file.closed


async def test_the_source_is_closed_when_the_client_goes_away() -> None:
    file = _File(PHOTO)
    res = stored_photo_response(_stream(file))

    async def send(message) -> None:
        if message["type"] == "http.response.body":
            raise OSError("client disconnected")

    with pytest.raises(Exception):
        await res(
            {"type": "http", "method": "GET", "asgi": {"spec_version": "2.4"}},
            AsyncMock(),
            send,
        )
    assert file.closed


def _request(if_none_match: str | None = None) -> MagicMock:
    request = MagicMock()
    request.headers = {"if-none-match": if_none_match} if if_none_match else {}
    return request


async def _preview(file: _File, if_none_match: str | None = None):
    container = MagicMock()
    container.upload_requests_service.get_request_photo_preview = AsyncMock(
        return_value=_stream(file)
    )
    return await preview_upload_request_photo(
        request=_request(if_none_match),
        request_id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        current_staff_user=MagicMock(),
        container=container,
    )


async def _avatar(file: _File, if_none_match: str | None = None):
    container = MagicMock()
    container.auth_service.open_avatar = AsyncMock(return_value=_stream(file))
    return await get_avatar_image(
        request=_request(if_none_match),
        current_user=MagicMock(user_id=uuid.uuid4()),
        container=container,
    )


@pytest.mark.parametrize("route", [_preview, _avatar])
async def test_a_held_copy_is_answered_without_reading_the_file(route) -> None:
    first = await route(_File(PHOTO))
    etag = first.headers["etag"]
    assert etag == f'"{hashlib.sha256(b"abc").hexdigest()[:32]}"'
    assert await body_of(first) == PHOTO

    file = _File(PHOTO)
    again = await route(file, etag)

    assert again.status_code == 304
    assert again.headers["etag"] == etag
    assert file.reads == 0
    assert file.closed


async def test_a_photo_only_on_drive_is_streamed_from_a_temporary_file(
    monkeypatch,
) -> None:
    async def missing(self, object_name):
        raise KeyError(object_name)

    monkeypatch.setattr("app.infra.minio.Bucket.open", missing)
    service = UserPhotoService(
        photo_querier=AsyncMock(),
        photo_face_querier=AsyncMock(),
        photo_approval_querier=AsyncMock(),
        staff_drive_service=AsyncMock(),
    )
    download = MagicMock(content=PHOTO)
    download.metadata.name = "drive.jpg"
    download.metadata.mime_type = "image/jpeg"
    monkeypatch.setattr(
        "app.service.user_photo.GoogleDriveClient.download_file",
        AsyncMock(return_value=download),
    )

    source = await service.open_photo(MagicMock(drive_file_id="d1"))

    assert (source.size, source.filename, source.content_type) == (
        len(PHOTO),
        "drive.jpg",
        "image/jpeg",
    )
    assert await body_of(stored_photo_response(source)) == PHOTO
