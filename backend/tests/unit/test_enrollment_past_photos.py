import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.service.past_photo_match import match_past_photos


def _container(match_user: AsyncMock) -> MagicMock:
    savepoint = MagicMock(entered=False, rolled_back=False)

    @asynccontextmanager
    async def begin_nested():
        savepoint.entered = True
        try:
            yield
        except Exception:
            savepoint.rolled_back = True
            raise

    container = MagicMock()
    container.conn.begin_nested = begin_nested
    container.past_photo_match_service.match_user = match_user
    container.savepoint = savepoint
    return container


@pytest.mark.asyncio
async def test_past_photos_are_matched_in_a_savepoint() -> None:
    user_id = uuid.uuid4()
    container = _container(AsyncMock())

    await match_past_photos(container.conn, container.past_photo_match_service, user_id)

    container.past_photo_match_service.match_user.assert_awaited_once_with(
        user_id, event_id=None
    )
    assert container.savepoint.entered


@pytest.mark.asyncio
async def test_a_failure_rolls_back_the_matching_but_not_the_enrolment() -> None:
    container = _container(AsyncMock(side_effect=RuntimeError("db")))

    # Does not raise.
    await match_past_photos(
        container.conn, container.past_photo_match_service, uuid.uuid4()
    )

    assert container.savepoint.rolled_back


def _async_items(items):
    async def gen():
        for item in items:
            yield item

    return gen()


@pytest.mark.asyncio
async def test_an_existing_approval_is_skipped_without_status_or_notification() -> None:
    from app.service.past_photo_match import PastPhotoMatchService

    face = MagicMock(
        faces_on_photo=3,
        photo_face_id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        distance=0.2,
    )
    faces = MagicMock()
    faces.widen_face_search = AsyncMock()
    faces.find_past_faces_for_user = MagicMock(return_value=_async_items([face]))
    approvals = MagicMock()
    approvals.create_photo_approval = AsyncMock(return_value=None)  # already exists
    photos = MagicMock()
    photos.update_photo_status = AsyncMock()
    notifications = MagicMock()
    notifications.create_notification = AsyncMock()

    service = PastPhotoMatchService(
        photo_face_querier=faces,
        photo_approval_querier=approvals,
        photo_querier=photos,
        photo_review_querier=AsyncMock(),
        notification_service=notifications,
    )

    result = await service.match_user(uuid.uuid4())

    photos.update_photo_status.assert_not_awaited()
    notifications.create_notification.assert_not_awaited()
    assert result.group_photos == 0
