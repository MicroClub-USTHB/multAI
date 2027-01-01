"""Send a response as the server would, and keep what it sent."""

import asyncio
import io

from fastapi.responses import Response
from starlette.types import Message

from app.infra.minio import ObjectStream


def stream_of(data: bytes, filename: str, content_type: str) -> ObjectStream:
    """A stored file that holds ``data``."""
    return ObjectStream.from_file(
        io.BytesIO(data),
        size=len(data),
        content_type=content_type,
        filename=filename,
    )


async def sent_chunks(res: Response) -> list[bytes]:
    chunks: list[bytes] = []

    async def send(message: Message) -> None:
        if message["type"] == "http.response.body" and message.get("body"):
            chunks.append(bytes(message["body"]))

    async def receive() -> Message:
        await asyncio.Event().wait()  # the client stays connected
        raise AssertionError

    scope = {"type": "http", "method": "GET", "asgi": {"spec_version": "2.4"}}
    await res(scope, receive, send)
    return chunks


async def body_of(res: Response) -> bytes:
    return b"".join(await sent_chunks(res))
