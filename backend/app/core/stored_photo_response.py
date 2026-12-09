"""Responses for photo bytes read from storage.

A stored object's type can come from whoever uploaded it (a direct upload's
presigned PUT sets it), and the API is served on the dashboard's own origin. So
a stored file is sent inline only when it is a photo, and never as a page."""

from __future__ import annotations

from fastapi.responses import Response

from app.core.constant import STORED_PHOTO_TYPES

_NEVER_A_PAGE = {
    "Content-Security-Policy": "sandbox",
    "X-Content-Type-Options": "nosniff",
}


def stored_photo_response(
    data: bytes,
    filename: str,
    content_type: str | None,
    headers: dict[str, str] | None = None,
) -> Response:
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    disposition = "inline"
    if media_type not in STORED_PHOTO_TYPES:
        media_type, disposition = "application/octet-stream", "attachment"
    return Response(
        content=data,
        media_type=media_type,
        headers={
            **(headers or {}),
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            **_NEVER_A_PAGE,
        },
    )
