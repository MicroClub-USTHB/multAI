import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.router.mobile import event as event_router
from app.service.user_photo import UserPhotoService
from tests.unit.test_past_photo_match import _service


async def test_joining_an_event_looks_for_the_member_in_its_photos() -> None:
    user = SimpleNamespace(user_id=uuid.uuid4())
    joined = SimpleNamespace(event_id=uuid.uuid4())
    container = MagicMock()
    container.event_service.join_event_by_code = AsyncMock(return_value=joined)

    with patch.object(event_router, "match_past_photos", AsyncMock()) as match:
        result = await event_router.join_event(
            SimpleNamespace(event_code="code"), container, user
        )

    assert result is joined
    match.assert_awaited_once_with(
        container.conn,
        container.past_photo_match_service,
        user.user_id,
        event_id=joined.event_id,
    )


async def test_past_photos_can_be_looked_for_in_one_event() -> None:
    service = _service([])
    user_id, event_id = uuid.uuid4(), uuid.uuid4()

    await service.match_user(user_id, event_id=event_id)

    kwargs = service._faces.find_past_faces_for_user.call_args.kwargs
    assert kwargs["user_id"] == user_id
    assert kwargs["event_id"] == event_id


async def test_a_public_photo_is_hidden_from_members_not_on_it() -> None:
    photo = SimpleNamespace(id=uuid.uuid4(), visibility="public")
    photos = MagicMock(
        get_photo_by_id=AsyncMock(return_value=photo),
        is_event_photo_for_member=AsyncMock(return_value=False),
    )
    faces = MagicMock(user_has_face_match_for_photo=AsyncMock(return_value=None))

    async def no_approvals(**kwargs):
        return
        yield

    approvals = MagicMock(get_photo_approvals_by_photo_id=no_approvals)
    service = UserPhotoService(
        photo_querier=photos,
        photo_face_querier=faces,
        photo_approval_querier=approvals,
        staff_drive_service=MagicMock(),
    )

    with pytest.raises(HTTPException) as exc:
        await service.get_viewable_photo(user_id=uuid.uuid4(), photo_id=photo.id)
    assert exc.value.status_code == 403
