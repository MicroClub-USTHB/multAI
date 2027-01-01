import datetime
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.http_cache import photo_etag
from app.router.staff.event_photos import (
    LowConfidencePhotoReviewRequest,
    get_event_photo_image,
    list_event_photos,
    review_low_confidence_photo,
)
from tests.asgi_body import body_of, stream_of


def _photo(event_id: uuid.UUID) -> MagicMock:
    p = MagicMock()
    p.id = uuid.uuid4()
    p.event_id = event_id
    p.visibility = "private"
    p.status = "approved"
    p.face_count = 2
    p.checks = 1
    p.day_number = None
    p.taken_at = None
    p.created_at = datetime.datetime(2026, 11, 1, tzinfo=datetime.timezone.utc)
    return p


@pytest.mark.asyncio
async def test_list_event_photos() -> None:
    event_id = uuid.uuid4()
    photos = [_photo(event_id), _photo(event_id)]

    async def gen(**_: object):
        for p in photos:
            yield p

    container = MagicMock()
    container.photo_querier.count_event_photos_for_staff = AsyncMock(return_value=7)
    container.photo_querier.count_event_photos_needing_review = AsyncMock(
        return_value=2
    )
    container.photo_querier.list_event_photos_for_staff = gen
    container.face_box_service.for_staff = AsyncMock(return_value={})

    res = await list_event_photos(
        event_id=event_id, limit=24, offset=0, _staff=MagicMock(), container=container
    )
    assert res.total == 7
    assert res.needs_look_total == 2
    assert [i.face_count for i in res.items] == [2, 2]
    assert [i.checks for i in res.items] == [1, 1]
    assert res.items[0].status == "approved"
    assert all(not item.needs_look for item in res.items)


@pytest.mark.asyncio
async def test_list_event_photos_needing_look_uses_filtered_queries() -> None:
    event_id = uuid.uuid4()
    photo = _photo(event_id)
    photo.low_confidence_faces = True
    photo.low_confidence_reviewed_at = None

    async def gen(**_: object):
        yield photo

    container = MagicMock()
    container.photo_querier.count_event_photos_needing_review = AsyncMock(
        return_value=1
    )
    container.photo_querier.list_event_photos_needing_review = gen
    container.face_box_service.for_staff = AsyncMock(return_value={})

    res = await list_event_photos(
        event_id=event_id,
        limit=24,
        offset=0,
        needs_look=True,
        _staff=MagicMock(),
        container=container,
    )

    assert res.total == 1
    assert res.needs_look_total == 1
    assert res.items[0].needs_look
    container.photo_querier.count_event_photos_for_staff.assert_not_called()


@pytest.mark.asyncio
async def test_review_low_confidence_photo_publishes_to_event() -> None:
    event_id = uuid.uuid4()
    photo = _photo(event_id)
    container = MagicMock()
    container.photo_querier.get_photo_by_id = AsyncMock(return_value=photo)
    container.photo_querier.resolve_low_confidence_photo_review = AsyncMock(
        return_value=photo.id
    )

    result = await review_low_confidence_photo(
        event_id=event_id,
        photo_id=photo.id,
        body=LowConfidencePhotoReviewRequest(decision="publish"),
        _staff=MagicMock(),
        container=container,
    )

    assert result == {"photo_id": str(photo.id), "visibility": "public"}
    container.photo_querier.resolve_low_confidence_photo_review.assert_awaited_once_with(
        photo_id=photo.id, event_id=event_id, visibility="public"
    )


@pytest.mark.asyncio
async def test_review_low_confidence_photo_keeps_private() -> None:
    event_id = uuid.uuid4()
    photo = _photo(event_id)
    container = MagicMock()
    container.photo_querier.get_photo_by_id = AsyncMock(return_value=photo)
    container.photo_querier.resolve_low_confidence_photo_review = AsyncMock(
        return_value=photo.id
    )

    result = await review_low_confidence_photo(
        event_id=event_id,
        photo_id=photo.id,
        body=LowConfidencePhotoReviewRequest(decision="keep_private"),
        _staff=MagicMock(),
        container=container,
    )

    assert result["visibility"] == "private"
    container.photo_querier.resolve_low_confidence_photo_review.assert_awaited_once_with(
        photo_id=photo.id, event_id=event_id, visibility="private"
    )


@pytest.mark.asyncio
async def test_review_low_confidence_photo_rejects_stale_review() -> None:
    event_id = uuid.uuid4()
    photo = _photo(event_id)
    container = MagicMock()
    container.photo_querier.get_photo_by_id = AsyncMock(return_value=photo)
    container.photo_querier.resolve_low_confidence_photo_review = AsyncMock(
        return_value=None
    )

    with pytest.raises(HTTPException) as exc_info:
        await review_low_confidence_photo(
            event_id=event_id,
            photo_id=photo.id,
            body=LowConfidencePhotoReviewRequest(decision="keep_private"),
            _staff=MagicMock(),
            container=container,
        )

    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_image_rejects_photo_from_another_event() -> None:
    container = MagicMock()
    container.photo_querier.get_photo_by_id = AsyncMock(
        return_value=_photo(uuid.uuid4())
    )
    with pytest.raises(HTTPException):
        await get_event_photo_image(
            event_id=uuid.uuid4(),
            photo_id=uuid.uuid4(),
            request=_request(),
            _staff=MagicMock(),
            container=container,
        )


def _request(if_none_match: str | None = None) -> MagicMock:
    request = MagicMock()
    request.headers = {"if-none-match": if_none_match} if if_none_match else {}
    return request


async def _image(container: MagicMock, photo: MagicMock, if_none_match=None):
    return await get_event_photo_image(
        event_id=photo.event_id,
        photo_id=photo.id,
        request=_request(if_none_match),
        _staff=MagicMock(),
        container=container,
    )


@pytest.mark.asyncio
async def test_image_is_sent_with_a_cache_tag() -> None:
    photo = _photo(uuid.uuid4())
    photo.storage_key = "events/x/1.jpg"
    container = MagicMock()
    container.photo_querier.get_photo_by_id = AsyncMock(return_value=photo)
    with patch(
        "app.router.staff.event_photos.Bucket.open",
        AsyncMock(return_value=stream_of(b"jpeg", "1.jpg", "image/jpeg")),
    ):
        res = await _image(container, photo)

    assert res.status_code == 200
    assert await body_of(res) == b"jpeg"
    assert res.headers["etag"] == photo_etag(photo.id, photo.storage_key)
    assert res.headers["cache-control"] == "private, max-age=3600"


@pytest.mark.asyncio
async def test_image_already_held_is_not_sent_again() -> None:
    photo = _photo(uuid.uuid4())
    photo.storage_key = "events/x/1.jpg"
    container = MagicMock()
    container.photo_querier.get_photo_by_id = AsyncMock(return_value=photo)
    read = AsyncMock()
    with patch("app.router.staff.event_photos.Bucket.open", read):
        res = await _image(
            container, photo, if_none_match=photo_etag(photo.id, photo.storage_key)
        )

    assert res.status_code == 304
    assert res.body == b""
    read.assert_not_awaited()


def test_only_team_leads_review_low_confidence_photos() -> None:
    from app.deps.cookie_auth import require_multi_team_lead_staff
    from app.router.staff.event_photos import router

    (route,) = [r for r in router.routes if r.path.endswith("/low-confidence-review")]  # type: ignore[attr-defined]
    dependencies = [d.call for d in route.dependant.dependencies]  # type: ignore[attr-defined]
    assert require_multi_team_lead_staff in dependencies
