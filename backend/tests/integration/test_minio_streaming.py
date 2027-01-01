"""Streaming from a real MinIO. A stream holds its connection until it has been
read, so slow clients must not use up the connections everything else needs."""

import asyncio
import io

import pytest
from fastapi import HTTPException

from app.infra.minio import STREAM_CHUNK_SIZE, Bucket
from tests.integration.test_minio_public_presign import (  # noqa: F401
    _init,
    docker_net,
    minio_port,
)

pytestmark = pytest.mark.docker


async def test_unread_streams_leave_storage_usable(minio_port):  # noqa: F811
    await _init(minio_port, "")
    bucket = Bucket("images", "")
    data = bytes(range(256)) * 12_000  # 3 MB
    await bucket.put_bytes(data=data, object_name="big.jpg", content_type="image/jpeg")

    async with asyncio.timeout(30):
        # Far more than the 10 connections the client's own pool allows.
        streams = [await bucket.open("big.jpg") for _ in range(25)]
        assert (await bucket.get("big.jpg"))[0] == data
        assert await bucket.stat("big.jpg") is not None

        for stream in streams:
            assert (stream.size, stream.content_type) == (len(data), "image/jpeg")
            assert stream.filename == "big.jpg" and stream.etag
            chunks = [chunk async for chunk in stream.chunks()]
            stream.close()
            assert b"".join(chunks) == data
            assert max(map(len, chunks)) <= STREAM_CHUNK_SIZE


def _cut(monkeypatch, bucket: Bucket) -> list:
    """Records the storage responses of the streams opened from now on, so a
    test can drop their connection as MinIO does."""
    responses: list = []
    get_object = Bucket.stream_client.get_object

    async def recorded(*args, **kwargs):
        responses.append(await get_object(*args, **kwargs))
        return responses[-1]

    monkeypatch.setattr(Bucket.stream_client, "get_object", recorded)
    return responses


async def test_a_dropped_read_goes_on_where_it_stopped(minio_port, monkeypatch):  # noqa: F811
    """MinIO closes the connection of a reader that takes nothing for a while."""
    await _init(minio_port, "")
    bucket = Bucket("images", "")
    data = bytes(range(256)) * 12_000
    await bucket.put_bytes(data=data, object_name="cut.jpg", content_type="image/jpeg")
    responses = _cut(monkeypatch, bucket)

    stream = await bucket.open("cut.jpg")
    chunks = stream.chunks()
    received = await anext(chunks)
    responses[-1].connection.transport.abort()
    received += b"".join([chunk async for chunk in chunks])
    stream.close()

    assert received == data
    assert len(responses) == 2


async def test_a_dropped_read_never_goes_on_with_another_file(minio_port, monkeypatch):  # noqa: F811
    await _init(minio_port, "")
    bucket = Bucket("images", "")
    data = b"a" * 3_000_000
    await bucket.put_bytes(data=data, object_name="new.jpg", content_type="image/jpeg")
    responses = _cut(monkeypatch, bucket)

    stream = await bucket.open("new.jpg")
    chunks = stream.chunks()
    received = await anext(chunks)
    await bucket.put_bytes(
        data=b"b" * 3_000_000, object_name="new.jpg", content_type="image/jpeg"
    )
    responses[-1].connection.transport.abort()

    with pytest.raises(Exception, match="PreconditionFailed"):
        async for chunk in chunks:
            received += chunk
    stream.close()

    assert set(received) == set(b"a")


async def test_opening_a_missing_object_is_a_404(minio_port):  # noqa: F811
    await _init(minio_port, "")
    with pytest.raises(HTTPException) as raised:
        await Bucket("images", "").open("nothing.jpg")
    assert raised.value.status_code == 404


async def test_a_peek_keeps_the_bytes_for_the_stream(minio_port):  # noqa: F811
    await _init(minio_port, "")
    bucket = Bucket("images", "")
    data = b"0123456789" * 10_000
    await bucket.put(
        _upload(data), "peeked.jpg"
    )
    stream = await bucket.open("peeked.jpg")
    assert await stream.peek(8192) == data[:8192]
    assert b"".join([chunk async for chunk in stream.chunks()]) == data
    stream.close()


def _upload(data: bytes):
    from fastapi import UploadFile
    from starlette.datastructures import Headers

    return UploadFile(
        io.BytesIO(data),
        filename="peeked.jpg",
        headers=Headers({"content-type": "image/jpeg"}),
    )
