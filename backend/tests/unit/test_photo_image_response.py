import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.http_cache import photo_etag
from app.router.photo_image import photo_image_response
from app.service.photo_variants import PhotoSize
from tests.asgi_body import body_of, stream_of

PHOTO_ID = uuid.uuid4()
KEY = "events/e/p.jpg"


def _request(if_none_match: str | None = None) -> MagicMock:
    request = MagicMock()
    request.headers = {"if-none-match": if_none_match} if if_none_match else {}
    return request


async def _get(size, *, variant=b"webp-bytes", if_none_match=None):
    open_variant = AsyncMock(
        return_value=None
        if variant is None
        else stream_of(variant, "v.webp", "image/webp")
    )
    open_original = AsyncMock(
        return_value=stream_of(b"original-bytes", "p.jpg", "image/jpeg")
    )
    res = await photo_image_response(
        request=_request(if_none_match),
        photo_id=PHOTO_ID,
        storage_key=KEY,
        size=size,
        cache_control="private, no-cache",
        open_variant=open_variant,
        open_original=open_original,
    )
    return res, open_variant, open_original


@pytest.mark.asyncio
async def test_a_thumbnail_is_served_when_it_exists() -> None:
    res, _, read_original = await _get(PhotoSize.THUMB)

    assert res.status_code == 200
    assert await body_of(res) == b"webp-bytes"
    assert res.media_type == "image/webp"
    assert res.headers["etag"] == photo_etag(PHOTO_ID, KEY, "thumb")
    read_original.assert_not_awaited()


@pytest.mark.asyncio
async def test_without_a_thumbnail_the_original_is_served_under_its_own_tag() -> None:
    res, _, read_original = await _get(PhotoSize.THUMB, variant=None)

    assert await body_of(res) == b"original-bytes"
    assert res.media_type == "image/jpeg"
    assert res.headers["etag"] == photo_etag(PHOTO_ID, KEY)
    read_original.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_held_thumbnail_is_not_sent_again() -> None:
    res, read_variant, _ = await _get(
        PhotoSize.THUMB, if_none_match=photo_etag(PHOTO_ID, KEY, "thumb")
    )

    assert res.status_code == 304
    read_variant.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_held_fallback_original_is_not_sent_again() -> None:
    res, _, read_original = await _get(
        PhotoSize.THUMB, variant=None, if_none_match=photo_etag(PHOTO_ID, KEY)
    )

    assert res.status_code == 304
    read_original.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_thumbnail_made_later_replaces_the_fallback() -> None:
    # The client holds the original it got as a fallback; the thumbnail now
    # exists, so it gets the thumbnail, not a 304.
    res, _, _ = await _get(PhotoSize.THUMB, if_none_match=photo_etag(PHOTO_ID, KEY))

    assert res.status_code == 200
    assert await body_of(res) == b"webp-bytes"


@pytest.mark.asyncio
async def test_the_original_by_default_never_looks_for_a_variant() -> None:
    res, read_variant, _ = await _get(PhotoSize.ORIGINAL)

    assert await body_of(res) == b"original-bytes"
    assert res.headers["etag"] == photo_etag(PHOTO_ID, KEY)
    read_variant.assert_not_awaited()


def test_each_size_has_its_own_tag() -> None:
    tags = {photo_etag(PHOTO_ID, KEY, s) for s in ("thumb", "medium")}
    tags.add(photo_etag(PHOTO_ID, KEY))
    assert len(tags) == 3
