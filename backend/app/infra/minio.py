import asyncio
import io
import random
import string
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import IO

from aiohttp import (
    ClientError,
    ClientPayloadError,
    ClientResponse,
    ClientSession,
    ClientTimeout,
    TCPConnector,
)
from aiohttp_retry import ExponentialRetry, RetryClient
from fastapi import UploadFile
from miniopy_async.commonconfig import CopySource
from miniopy_async.error import S3Error
from miniopy_async.api import Minio

from app.core.utils import check_extension
from app.core.exceptions import AppException
from app.core.constant import (
    DEFAULT_CONTENT_TYPE,
    DOCUMENTS_BUCKET_NAME as CORE_DOCUMENTS_BUCKET_NAME,
    IMAGES_BUCKET_NAME as CORE_IMAGES_BUCKET_NAME,
    WA_SIM_BUCKET_NAME as CORE_WA_SIM_BUCKET_NAME,
)


# Re-export bucket names for compatibility with existing imports.
IMAGES_BUCKET_NAME = CORE_IMAGES_BUCKET_NAME
DOCUMENTS_BUCKET_NAME = CORE_DOCUMENTS_BUCKET_NAME
WA_SIM_BUCKET_NAME = CORE_WA_SIM_BUCKET_NAME


async def init_minio_client(
    minio_host: str,
    minio_port: int,
    minio_root_user: str,
    minio_root_password: str,
    *,
    public_endpoint: str = "",
    public_secure: bool = True,
    region: str = "us-east-1",
) -> None:
    Bucket.client = Minio(
        f"{minio_host}:{minio_port}",
        access_key=minio_root_user,
        secret_key=minio_root_password,
        secure=False,
    )
    Bucket.stream_client = Minio(
        f"{minio_host}:{minio_port}",
        access_key=minio_root_user,
        secret_key=minio_root_password,
        secure=False,
        session=_streaming_session(),
    )

    # Presigned URLs are handed to browsers, so they must be signed for the
    # host the browser reaches (SigV4 covers the Host header). That host is
    # not the internal one, so a second client signs them. The region is passed
    # explicitly: without it the client would call GetBucketLocation on the
    # public host from inside the container before signing.
    Bucket.signing_client = (
        Minio(
            public_endpoint,
            access_key=minio_root_user,
            secret_key=minio_root_password,
            secure=public_secure,
            region=region,
        )
        if public_endpoint
        else None
    )

    for bucket_name in [IMAGES_BUCKET_NAME, DOCUMENTS_BUCKET_NAME, WA_SIM_BUCKET_NAME]:
        if not await Bucket.client.bucket_exists(bucket_name):
            await Bucket.client.make_bucket(bucket_name)


@dataclass(frozen=True)
class ObjectStat:
    size: int
    content_type: str


# How much of a streamed object is held at a time.
STREAM_CHUNK_SIZE = 64 * 1024


class ObjectStream:
    """A stored file read piece by piece, so it is never all in memory. Whoever
    opens one has to close it."""

    def __init__(
        self,
        *,
        read: Callable[[int], Awaitable[bytes]],
        close: Callable[[], object],
        size: int | None,
        content_type: str,
        filename: str,
        etag: str = "",
    ) -> None:
        self._read = read
        self._close = close
        self._head = b""
        self.size = size
        self.content_type = content_type
        self.filename = filename
        # The storage's tag of these bytes.
        self.etag = etag

    @classmethod
    def from_file(
        cls,
        file: IO[bytes],
        *,
        size: int,
        content_type: str,
        filename: str,
        etag: str = "",
    ) -> "ObjectStream":
        async def read(length: int) -> bytes:
            return await asyncio.to_thread(file.read, length)

        return cls(
            read=read,
            close=file.close,
            size=size,
            content_type=content_type,
            filename=filename,
            etag=etag,
        )

    async def peek(self, length: int) -> bytes:
        """The first bytes, which ``chunks`` still yields."""
        while len(self._head) < length:
            chunk = await self._read(length - len(self._head))
            if not chunk:
                break
            self._head += chunk
        return self._head

    async def chunks(self) -> AsyncIterator[bytes]:
        if self._head:
            head, self._head = self._head, b""
            yield head
        while chunk := await self._read(STREAM_CHUNK_SIZE):
            yield chunk

    def close(self) -> None:
        self._close()


class _ResumingRead:
    """Reads one object's GET, asking for the rest when the connection drops.

    MinIO drops it once the reader has taken nothing for about 30 seconds,
    which a paused download or a slow phone does."""

    def __init__(
        self,
        response: ClientResponse,
        reopen: Callable[[int], Awaitable[ClientResponse]],
    ) -> None:
        self._response = response
        self._reopen = reopen
        self._size = response.content_length
        self._offset = 0

    async def read(self, length: int) -> bytes:
        reopened = False
        while True:
            error: Exception | None = None
            try:
                chunk = await self._response.content.read(length)
            except (ClientError, TimeoutError) as exc:
                chunk, error = b"", exc
            if chunk:
                self._offset += len(chunk)
                return chunk
            if error is None and (self._size is None or self._offset >= self._size):
                return b""
            # Give up when a fresh request brought nothing either.
            if reopened or self._size is None:
                raise error or ClientPayloadError("Storage sent less than the file")
            self._response.close()
            self._response = await self._reopen(self._offset)
            reopened = True

    def close(self) -> None:
        self._response.close()


def _streaming_session() -> RetryClient:
    """Connections for streamed reads. A stream keeps its connection for as long
    as its reader takes, so these are not capped and not shared with the other
    storage calls (the client's own pool holds 10)."""
    seconds = 5 * 60
    return RetryClient(
        ClientSession(
            connector=TCPConnector(limit=0),
            timeout=ClientTimeout(connect=seconds, sock_read=seconds),
            # What is buffered ahead of a slow reader: 256 KB by default.
            read_bufsize=STREAM_CHUNK_SIZE,
        ),
        retry_options=ExponentialRetry(
            attempts=5, factor=0.2, statuses={500, 502, 503, 504}
        ),
    )


class Bucket:
    bucket_name: str
    file_prefix: str
    client: Minio
    # Only for ``open``; see _streaming_session.
    stream_client: Minio
    # Only set when a public endpoint is configured; see init_minio_client.
    signing_client: Minio | None = None

    def __init__(self, bucket_name: str, file_prefix: str):
        self.bucket_name = bucket_name
        self.file_prefix = file_prefix

    def _object_path(self, object_name: str) -> str:
        if self.file_prefix:
            return f"{self.file_prefix}/{object_name}"
        return object_name

    async def put(self, file: UploadFile, object_name: str | None = None) -> str:
        if object_name is None:
            object_name = str(uuid.uuid4())

        if file.content_type is None:
            file.content_type = DEFAULT_CONTENT_TYPE

        if file.filename is None:
            file.filename = object_name

        await self.client.put_object(
            bucket_name=self.bucket_name,
            object_name=self._object_path(object_name),
            data=file.file,
            length=-1,
            part_size=10 * 1024 * 1024,
            content_type=file.content_type,
            metadata={
                "filename": file.filename,
            },
        )
        return object_name

    async def get(self, object_name: str, *, length: int = 0) -> tuple[bytes, str, str]:
        """Read an object, or only its first ``length`` bytes when given."""
        try:
            res = await self.client.get_object(
                bucket_name=self.bucket_name,
                object_name=self._object_path(object_name),
                length=length,
            )
        except S3Error as e:
            if e.code == "NoSuchKey":
                raise AppException.not_found("File not found")
            else:
                raise e

        data = await res.read()
        content_type = res.content_type if res.content_type else DEFAULT_CONTENT_TYPE
        filename = res.headers.get("x-amz-meta-filename", f"{object_name}")

        res.close()
        return (data, filename, content_type)

    async def open(self, object_name: str) -> ObjectStream:
        """Like ``get``, without reading the object yet."""
        try:
            res = await self.stream_client.get_object(
                bucket_name=self.bucket_name,
                object_name=self._object_path(object_name),
            )
        except S3Error as e:
            if e.code == "NoSuchKey":
                raise AppException.not_found("File not found")
            raise

        etag = res.headers.get("ETag", "")

        async def rest(offset: int) -> ClientResponse:
            return await self.stream_client.get_object(
                bucket_name=self.bucket_name,
                object_name=self._object_path(object_name),
                offset=offset,
                # Never the end of one file after the start of another.
                request_headers={"If-Match": etag},
            )

        reader = _ResumingRead(res, rest)
        return ObjectStream(
            read=reader.read,
            close=reader.close,
            size=res.content_length,
            content_type=res.content_type or DEFAULT_CONTENT_TYPE,
            filename=res.headers.get("x-amz-meta-filename", f"{object_name}"),
            etag=etag,
        )

    async def delete(self, object_name: str) -> None:
        await self.client.remove_object(
            bucket_name=self.bucket_name,
            object_name=self._object_path(object_name),
        )

    async def put_bytes(
        self,
        *,
        data: bytes,
        object_name: str,
        content_type: str,
        filename: str | None = None,
    ) -> str:
        await self.client.put_object(
            bucket_name=self.bucket_name,
            object_name=self._object_path(object_name),
            data=io.BytesIO(data),
            length=len(data),
            part_size=10 * 1024 * 1024,
            content_type=content_type,
            metadata={"filename": filename or object_name},
        )
        return object_name

    async def copy(self, *, source_object_name: str, target_object_name: str) -> str:
        await self.client.copy_object(
            bucket_name=self.bucket_name,
            object_name=self._object_path(target_object_name),
            source=CopySource(
                self.bucket_name,
                self._object_path(source_object_name),
            ),
        )
        return target_object_name

    async def presigned_put_url(self, object_name: str, *, expires_seconds: int) -> str:
        signer = self.signing_client or self.client
        return await signer.presigned_put_object(
            bucket_name=self.bucket_name,
            object_name=self._object_path(object_name),
            expires=timedelta(seconds=expires_seconds),
        )

    async def stat(self, object_name: str) -> ObjectStat | None:
        try:
            result = await self.client.stat_object(
                bucket_name=self.bucket_name,
                object_name=self._object_path(object_name),
            )
        except S3Error as e:
            if e.code == "NoSuchKey":
                return None
            raise
        return ObjectStat(
            size=result.size or 0,
            content_type=result.content_type or DEFAULT_CONTENT_TYPE,
        )


image_ext_content_type_map = {
    "apng": ["image/apng"],
    "avif": ["image/avif"],
    "gif": ["image/gif"],
    "jpeg": ["image/jpeg"],
    "jpg": ["image/jpeg"],
    "png": ["image/png", "image/x-citrix-png"],
    "svg": ["image/svg+xml"],
    "webp": ["image/webp"],
    "ico": ["image/x-icon", "image/vnd.microsoft.icon"],
}


class ImageBucket(Bucket):
    def __init__(self, file_prefix: str):
        super().__init__(IMAGES_BUCKET_NAME, file_prefix)

    async def put(self, file: UploadFile, object_name: str | None = None) -> str:
        check_extension(file, image_ext_content_type_map)
        return await super().put(file, object_name)


class DocumentBucket(Bucket):
    def __init__(self, file_prefix: str):
        super().__init__(DOCUMENTS_BUCKET_NAME, file_prefix)


class WaSimBucket(Bucket):
    def __init__(self) -> None:
        super().__init__(WA_SIM_BUCKET_NAME, "")

    async def put(self, file: UploadFile, object_name: str | None = None) -> str:
        if object_name is None:
            object_name = "".join(random.choice(string.digits) for _ in range(16))
        return await super().put(file, object_name)
