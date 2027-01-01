import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.core.http_cache import etag_matches, photo_etag
from app.router.mobile.photos import get_photo_image
from tests.asgi_body import body_of, stream_of


def _photo() -> MagicMock:
    photo = MagicMock()
    photo.id = uuid.uuid4()
    photo.storage_key = "events/e/p.jpg"
    return photo


def _container(photo: MagicMock) -> MagicMock:
    container = MagicMock()
    container.user_photo_service.get_viewable_photo = AsyncMock(return_value=photo)
    container.user_photo_service.open_photo = AsyncMock(
        return_value=stream_of(b"jpeg-bytes", "p.jpg", "image/jpeg")
    )
    return container


def _request(if_none_match: str | None = None) -> MagicMock:
    request = MagicMock()
    request.headers = {"if-none-match": if_none_match} if if_none_match else {}
    return request


async def _get(container: MagicMock, photo: MagicMock, if_none_match=None):
    return await get_photo_image(
        photo_id=photo.id,
        request=_request(if_none_match),
        current_user=MagicMock(user_id=uuid.uuid4()),
        container=container,
    )


@pytest.mark.asyncio
async def test_first_load_sends_the_image_with_its_tag() -> None:
    photo = _photo()
    container = _container(photo)

    res = await _get(container, photo)

    assert res.status_code == 200
    assert await body_of(res) == b"jpeg-bytes"
    assert res.headers["etag"] == photo_etag(photo.id, photo.storage_key)
    assert res.headers["cache-control"] == "private, no-cache"


@pytest.mark.asyncio
async def test_an_image_the_member_holds_is_not_sent_again() -> None:
    photo = _photo()
    container = _container(photo)

    res = await _get(
        container, photo, if_none_match=photo_etag(photo.id, photo.storage_key)
    )

    assert res.status_code == 304
    assert res.body == b""
    container.user_photo_service.open_photo.assert_not_awaited()


@pytest.mark.asyncio
async def test_access_is_checked_even_for_a_cached_copy() -> None:
    photo = _photo()
    container = _container(photo)
    container.user_photo_service.get_viewable_photo.side_effect = HTTPException(403)

    with pytest.raises(HTTPException):
        await _get(
            container, photo, if_none_match=photo_etag(photo.id, photo.storage_key)
        )
    container.user_photo_service.open_photo.assert_not_awaited()


def test_etag_matching() -> None:
    etag = photo_etag(uuid.uuid4(), "k")
    assert etag_matches(etag, etag)
    assert etag_matches(f'"other", W/{etag}', etag)
    assert etag_matches("*", etag)
    assert not etag_matches(None, etag)
    assert not etag_matches('"other"', etag)
    assert photo_etag(uuid.UUID(int=1), "a") != photo_etag(uuid.UUID(int=1), "b")
