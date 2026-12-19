import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.service.past_photo_match import PastPhotoMatches, PastPhotoMatchService
from db.generated.photo_faces import FindPastFacesForUserRow


def _face(faces_on_photo: int, distance: float = 0.2) -> FindPastFacesForUserRow:
    return FindPastFacesForUserRow(
        photo_face_id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        distance=distance,
        faces_on_photo=faces_on_photo,
    )


def _service(found: list[FindPastFacesForUserRow]) -> PastPhotoMatchService:
    faces = MagicMock()

    async def find(**kwargs):
        for face in found:
            yield face

    faces.find_past_faces_for_user = MagicMock(side_effect=find)
    faces.create_face_match = AsyncMock()
    faces.widen_face_search = AsyncMock()
    return PastPhotoMatchService(
        photo_face_querier=faces,
        photo_approval_querier=AsyncMock(),
        photo_querier=AsyncMock(),
        photo_review_querier=AsyncMock(),
        notification_service=AsyncMock(),
    )


@pytest.mark.asyncio
async def test_a_photo_of_the_member_alone_goes_to_their_photos() -> None:
    face = _face(faces_on_photo=1, distance=0.21)
    service = _service([face])
    user_id = uuid.uuid4()

    result = await service.match_user(user_id)

    assert result == PastPhotoMatches(own_photos=1, group_photos=0)
    service._faces.create_face_match.assert_awaited_once_with(
        photo_face_id=face.photo_face_id, user_id=user_id, confidence=0.21
    )
    service._approvals.create_photo_approval.assert_not_awaited()
    service._photos.update_photo_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_group_photo_waits_for_the_member_to_approve_it() -> None:
    face = _face(faces_on_photo=4)
    service = _service([face])
    user_id = uuid.uuid4()

    result = await service.match_user(user_id)

    assert result == PastPhotoMatches(own_photos=0, group_photos=1)
    service._approvals.create_photo_approval.assert_awaited_once_with(
        photo_id=face.photo_id, user_id=user_id, decision="pending"
    )
    # Hidden again until the whole group, newcomer included, has approved.
    service._photos.update_photo_status.assert_awaited_once_with(
        id=face.photo_id, status="pending"
    )
    service._faces.create_face_match.assert_not_awaited()


@pytest.mark.asyncio
async def test_one_notification_per_kind_whatever_the_number_of_photos() -> None:
    service = _service([_face(1), _face(1), _face(1), _face(3), _face(2)])

    await service.match_user(uuid.uuid4())

    sent = service._notifications.create_notification.call_args_list
    assert [c.kwargs["type"] for c in sent] == ["face_match", "photo_approval"]
    assert sent[0].kwargs["payload"] == {
        "title": "We found you in past photos",
        "body": "3 photos of you are in your gallery.",
        "count": 3,
    }
    assert sent[1].kwargs["payload"]["count"] == 2


@pytest.mark.asyncio
async def test_nothing_found_sends_nothing() -> None:
    service = _service([])

    assert await service.match_user(uuid.uuid4()) == PastPhotoMatches(0, 0)

    service._notifications.create_notification.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_failed_notification_keeps_the_matches() -> None:
    service = _service([_face(1)])
    service._notifications.create_notification.side_effect = RuntimeError("push")

    result = await service.match_user(uuid.uuid4())

    assert result.own_photos == 1
