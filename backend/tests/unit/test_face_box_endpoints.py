"""Every photo list a member or the staff gets says where the faces are."""

import datetime
import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.router.mobile.photo_approval import list_my_approvals
from app.router.mobile.photos import list_event_photos, list_my_photos
from app.router.staff.event_photos import list_event_photos as list_staff_photos
from app.service.face_boxes import FaceBoxService

BBOX = json.dumps(
    {"x1": 30, "y1": 40, "x2": 60, "y2": 80, "image_width": 300, "image_height": 200}
)
BOX = {"x1": 0.1, "y1": 0.2, "x2": 0.2, "y2": 0.4}


def _photo(photo_id: uuid.UUID) -> SimpleNamespace:
    return SimpleNamespace(
        id=photo_id,
        event_id=uuid.uuid4(),
        visibility="private",
        status="approved",
        taken_at=None,
        day_number=None,
        created_at=datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc),
        face_count=1,
        checks=1,
        low_confidence_faces=False,
        low_confidence_reviewed_at=None,
    )


def _stream(rows: list):
    async def stream(*_: object, **__: object):
        for row in rows:
            yield row

    return MagicMock(side_effect=stream)


def _container(photo_with_face: uuid.UUID) -> MagicMock:
    """The real FaceBoxService over a querier holding one face, linked to the
    caller, on one of the photos."""
    face = SimpleNamespace(
        photo_id=photo_with_face,
        bbox=BBOX,
        is_linked=True,
        was_asked=False,
        distance=0.1,
    )
    querier = MagicMock()
    querier.list_face_boxes_for_member = _stream([face])
    querier.list_face_boxes_for_photos = _stream([face])
    container = MagicMock()
    container.face_querier = querier
    container.face_box_service = FaceBoxService(photo_face_querier=querier)
    container.user_collections_service.favorite_ids = AsyncMock(return_value=set())
    container.not_me_service.linked_photo_ids = AsyncMock(return_value=set())
    return container


def _assert_asked_once_for(
    container: MagicMock, user_id: uuid.UUID, *photo_ids: uuid.UUID
) -> None:
    container.face_querier.list_face_boxes_for_member.assert_called_once_with(
        user_id=user_id, photo_ids=list(photo_ids)
    )


@pytest.mark.asyncio
async def test_my_photos_carry_their_face_boxes() -> None:
    user_id, with_face, without = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    container = _container(with_face)
    container.user_photo_service.list_photos = AsyncMock(
        return_value=[_photo(with_face), _photo(without)]
    )

    items = await list_my_photos(
        event_id=None,
        sort="desc",
        limit=50,
        offset=0,
        current_user=MagicMock(user_id=user_id),
        container=container,
    )

    assert [item["faces"] for item in items] == [[{**BOX, "is_me": True}], []]
    _assert_asked_once_for(container, user_id, with_face, without)


@pytest.mark.asyncio
async def test_event_photos_carry_their_face_boxes() -> None:
    user_id, with_face, without = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    container = _container(with_face)
    container.user_photo_service.list_event_photos = AsyncMock(
        return_value=[_photo(with_face), _photo(without)]
    )
    container.user_photo_service.count_event_photos = AsyncMock(return_value=2)

    page = await list_event_photos(
        event_id=uuid.uuid4(),
        sort="desc",
        limit=50,
        offset=0,
        current_user=MagicMock(user_id=user_id),
        container=container,
    )

    assert [item["faces"] for item in page["items"]] == [  # type: ignore[attr-defined]
        [{**BOX, "is_me": True}],
        [],
    ]
    _assert_asked_once_for(container, user_id, with_face, without)


@pytest.mark.asyncio
async def test_approvals_carry_their_face_boxes() -> None:
    user_id, with_face, without = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    container = _container(with_face)
    container.photo_approval_querier.list_approvals_by_user_and_status = _stream(
        [
            SimpleNamespace(
                id=uuid.uuid4(), photo_id=photo_id, decision="pending", decided_at=None
            )
            for photo_id in (with_face, without)
        ]
    )

    items = await list_my_approvals(
        status="pending",
        limit=50,
        offset=0,
        current_user=MagicMock(user_id=user_id),
        container=container,
    )

    assert [item["faces"] for item in items] == [[{**BOX, "is_me": True}], []]
    _assert_asked_once_for(container, user_id, with_face, without)


@pytest.mark.asyncio
async def test_staff_event_photos_carry_unlabelled_face_boxes() -> None:
    with_face, without = uuid.uuid4(), uuid.uuid4()
    container = _container(with_face)
    container.photo_querier.count_event_photos_for_staff = AsyncMock(return_value=2)
    container.photo_querier.count_event_photos_needing_review = AsyncMock(
        return_value=0
    )
    container.photo_querier.list_event_photos_for_staff = _stream(
        [_photo(with_face), _photo(without)]
    )

    page = await list_staff_photos(
        event_id=uuid.uuid4(),
        limit=24,
        offset=0,
        _staff=MagicMock(),
        container=container,
    )

    assert [item.model_dump()["faces"] for item in page.items] == [[BOX], []]
    container.face_querier.list_face_boxes_for_photos.assert_called_once_with(
        photo_ids=[with_face, without]
    )
