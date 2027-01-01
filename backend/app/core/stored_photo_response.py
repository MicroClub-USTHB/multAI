"""Responses for photo bytes read from storage.

They are streamed: a client that reads slowly holds a piece of the file in the
API's memory, not all of it.

A stored object's type can come from whoever uploaded it (a direct upload's
presigned PUT sets it), and the API is served on the dashboard's own origin. So
a stored file is sent inline only when it is a photo, and never as a page."""

from __future__ import annotations

from fastapi.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from app.core.constant import STORED_PHOTO_TYPES
from app.infra.minio import ObjectStream

_NEVER_A_PAGE = {
    "Content-Security-Policy": "sandbox",
    "X-Content-Type-Options": "nosniff",
}


class ObjectResponse(StreamingResponse):
    """Streams a stored file, and closes it however the response ends."""

    def __init__(
        self, source: ObjectStream, *, media_type: str, headers: dict[str, str]
    ) -> None:
        if source.size is not None:
            headers = {**headers, "Content-Length": str(source.size)}
        super().__init__(source.chunks(), media_type=media_type, headers=headers)
        self._source = source

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._source.close()


def stored_photo_response(
    source: ObjectStream,
    headers: dict[str, str] | None = None,
) -> ObjectResponse:
    media_type = (source.content_type or "").split(";", 1)[0].strip().lower()
    disposition = "inline"
    if media_type not in STORED_PHOTO_TYPES:
        media_type, disposition = "application/octet-stream", "attachment"
    return ObjectResponse(
        source,
        media_type=media_type,
        headers={
            **(headers or {}),
            "Content-Disposition": f'{disposition}; filename="{source.filename}"',
            **_NEVER_A_PAGE,
        },
    )
