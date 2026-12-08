"""The image response shared by the member and staff photo endpoints."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from fastapi import Request
from fastapi.responses import Response

from app.core.http_cache import etag_matches, photo_etag
from app.service.photo_variants import (
    VARIANT_CONTENT_TYPE,
    PhotoSize,
    variant_filename,
)


async def photo_image_response(
    *,
    request: Request,
    photo_id: UUID,
    storage_key: str,
    size: PhotoSize,
    cache_control: str,
    read_variant: Callable[[PhotoSize], Awaitable[bytes | None]],
    read_original: Callable[[], Awaitable[tuple[bytes, str, str]]],
) -> Response:
    """The photo at the asked size, or its original when it has no smaller
    copy. Answers 304 without reading anything when the client already holds
    what it would get."""
    if_none_match = request.headers.get("if-none-match")

    if size is not PhotoSize.ORIGINAL:
        etag = photo_etag(photo_id, storage_key, size.value)
        headers = {"Cache-Control": cache_control, "ETag": etag}
        if etag_matches(if_none_match, etag):
            return Response(status_code=304, headers=headers)
        data = await read_variant(size)
        if data is not None:
            return Response(
                content=data,
                media_type=VARIANT_CONTENT_TYPE,
                headers={
                    "Content-Disposition": (
                        f'inline; filename="{variant_filename(photo_id, size)}"'
                    ),
                    **headers,
                },
            )

    # The original: asked for, or the photo has no smaller copy. It keeps its
    # own tag, so a client that got it as a fallback revalidates it with a 304.
    etag = photo_etag(photo_id, storage_key)
    headers = {"Cache-Control": cache_control, "ETag": etag}
    if etag_matches(if_none_match, etag):
        return Response(status_code=304, headers=headers)
    data, filename, content_type = await read_original()
    return Response(
        content=data,
        media_type=content_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"', **headers},
    )
