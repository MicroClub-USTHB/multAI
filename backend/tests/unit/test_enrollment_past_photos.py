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
