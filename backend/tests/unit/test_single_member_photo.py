"""A group photo where a single member is recognised goes straight to them
when they are its main face and clearly recognised; otherwise they are asked
to approve it, as for any group photo."""

import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.service.face_embedding import DetectedFace
from app.service.past_photo_match import PastPhotoMatches, PastPhotoMatchService
from app.service.single_member_photo import face_area, goes_straight_to_member
from app.worker.photo_worker.main import PhotoWorker
from app.worker.photo_worker.schema.event import PhotoProcessEvent
from app.worker.photo_worker.settings import settings as worker_settings
from db.generated.photo_faces import FindPastFacesForUserRow, ListPhotoFaceBoxesRow


async def _aiter(items):
    for item in items:
        yield item


# --- the rule ---------------------------------------------------------------


def _straight(
    distance: float = 0.2,
    member: float | None = 10_000,
    areas: list[float | None] | None = None,
    others: int = 0,
) -> bool:
    return goes_straight_to_member(
        distance=distance,
        member_face_area=member,
        face_areas=[member, 400.0] if areas is None else areas,
        other_members_on_photo=others,
    )


def test_the_main_face_clearly_recognised_goes_straight() -> None:
    assert _straight()


def test_another_member_on_the_photo_keeps_the_approval() -> None:
    assert not _straight(others=1)


@pytest.mark.parametrize(
    ("distance", "straight"), [(0.3499, True), (0.35, False), (0.45, False)]
)
def test_only_a_clear_match_goes_straight(distance: float, straight: bool) -> None:
    assert _straight(distance=distance) is straight


@pytest.mark.parametrize(
    ("member", "straight"), [(5_000, True), (4_999, False), (900, False)]
)
def test_the_member_must_be_the_main_face(member: float, straight: bool) -> None:
    # Half the area of the largest face, the poster or person in front.
    assert _straight(member=member, areas=[member, 10_000.0]) is straight


def test_without_a_face_box_the_member_is_asked() -> None:
    assert not _straight(member=None, areas=[None, None])


def test_faces_without_a_box_do_not_count_as_the_largest() -> None:
    assert _straight(member=900, areas=[900.0, None])


def test_a_max_distance_of_zero_turns_it_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker_settings, "single_member_max_distance", 0.0)
    assert not _straight(distance=0.01)


@pytest.mark.parametrize(
    ("bbox", "area"),
    [
        ('{"x1": 10, "y1": 20, "x2": 30, "y2": 60}', 800.0),
        ({"x1": 0, "y1": 0, "x2": 5, "y2": 4, "image_width": 100}, 20.0),
        (None, None),
        ("not json", None),
        ('{"x1": 10}', None),
        ('{"x1": 30, "y1": 0, "x2": 10, "y2": 5}', None),
    ],
)
def test_face_area(bbox: object, area: float | None) -> None:
    assert face_area(bbox) == area


# --- photo worker -----------------------------------------------------------


def _face(x: float, size: float) -> DetectedFace:
    return DetectedFace(
        bbox=(x, 0.0, x + size, size),
        embedding=[0.1] * 512,
        image_width=4000,
        image_height=3000,
    )


def _worker(matches: list[tuple[uuid.UUID | None, float]], on_photo=()) -> PhotoWorker:
    """matches: the member each face looks most like, and how close."""
    faces = AsyncMock()
    rows = [
        MagicMock(photo_face_id=uuid.uuid4(), user_id=user_id, distance=distance)
        for user_id, distance in matches
    ]
    faces.insert_photo_face_find_member.side_effect = rows
    faces.list_members_on_photo = MagicMock(side_effect=lambda **_: _aiter(on_photo))
    approvals = AsyncMock()
    approvals.create_photo_approval.side_effect = lambda **kw: MagicMock(
        user_id=kw["user_id"], photo_id=kw["photo_id"]
    )
    worker = PhotoWorker(
        conn=AsyncMock(),
        face_embedding_service=AsyncMock(),
        single_face_service=AsyncMock(),
        user_notification_service=AsyncMock(),
        photo_face_querier=faces,
        photo_querier=AsyncMock(),
        photo_approval_querier=approvals,
    )
    worker.rows = rows  # type: ignore[attr-defined]
    return worker


def _event() -> PhotoProcessEvent:
    return PhotoProcessEvent(photo_id=uuid.uuid4(), image_ref="minio://images/a.jpg")


def _notified(worker: PhotoWorker) -> list[tuple[uuid.UUID, str]]:
    return [
        (c.kwargs["user_id"], c.kwargs["type"])
        for c in worker._notification_service.create_notification.await_args_list  # type: ignore[attr-defined]
    ]


@pytest.mark.asyncio
async def test_one_member_in_front_of_strangers_gets_the_photo() -> None:
    sara = uuid.uuid4()
    worker = _worker([(sara, 0.2), (None, 0), (None, 0)])
    event = _event()

    matched = await worker._handle_group_photo(
        event, [_face(0, 400), _face(1000, 60), _face(2000, 40)]
    )

    assert matched is True
    worker._photo_face_querier.create_face_match.assert_awaited_once_with(  # type: ignore[attr-defined]
        photo_face_id=worker.rows[0].photo_face_id,
        user_id=sara,
        confidence=0.2,  # type: ignore[attr-defined]
    )
    worker._photo_querier.update_photo_status.assert_awaited_once_with(  # type: ignore[attr-defined]
        id=event.photo_id, status="approved"
    )
    worker._approval_querier.create_photo_approval.assert_not_awaited()  # type: ignore[attr-defined]
    assert _notified(worker) == [(sara, "face_match")]


@pytest.mark.asyncio
async def test_a_member_in_the_background_is_asked() -> None:
    sara = uuid.uuid4()
    worker = _worker([(None, 0), (sara, 0.2)])
    event = _event()

    await worker._handle_group_photo(event, [_face(0, 400), _face(1000, 100)])

    worker._photo_face_querier.create_face_match.assert_not_awaited()  # type: ignore[attr-defined]
    worker._approval_querier.create_photo_approval.assert_awaited_once_with(  # type: ignore[attr-defined]
        photo_id=event.photo_id, user_id=sara, decision="pending"
    )
    worker._photo_querier.update_photo_status.assert_not_awaited()  # type: ignore[attr-defined]
    assert _notified(worker) == [(sara, "photo_approval")]


@pytest.mark.asyncio
async def test_a_weak_match_is_asked() -> None:
    sara = uuid.uuid4()
    worker = _worker([(sara, 0.41), (None, 0)])

    await worker._handle_group_photo(_event(), [_face(0, 400), _face(1000, 60)])

    worker._photo_face_querier.create_face_match.assert_not_awaited()  # type: ignore[attr-defined]
    assert _notified(worker) == [(sara, "photo_approval")]


@pytest.mark.asyncio
async def test_two_members_are_both_asked() -> None:
    sara, ali = uuid.uuid4(), uuid.uuid4()
    worker = _worker([(sara, 0.1), (ali, 0.1)])

    await worker._handle_group_photo(_event(), [_face(0, 400), _face(1000, 380)])

    worker._photo_face_querier.create_face_match.assert_not_awaited()  # type: ignore[attr-defined]
    assert sorted(_notified(worker)) == sorted(
        [(sara, "photo_approval"), (ali, "photo_approval")]
    )


@pytest.mark.asyncio
async def test_a_member_on_two_faces_counts_once_with_the_closest() -> None:
    # Their face and their face on a poster behind them.
    sara = uuid.uuid4()
    worker = _worker([(sara, 0.3), (sara, 0.2)])

    await worker._handle_group_photo(_event(), [_face(0, 400), _face(1000, 390)])

    worker._photo_face_querier.create_face_match.assert_awaited_once_with(  # type: ignore[attr-defined]
        photo_face_id=worker.rows[1].photo_face_id,
        user_id=sara,
        confidence=0.2,  # type: ignore[attr-defined]
    )


@pytest.mark.asyncio
async def test_analysed_again_it_changes_nothing() -> None:
    sara = uuid.uuid4()
    worker = _worker([(sara, 0.2), (None, 0)], on_photo=[sara])

    assert await worker._handle_group_photo(_event(), [_face(0, 400), _face(1000, 60)])

    worker._photo_face_querier.create_face_match.assert_not_awaited()  # type: ignore[attr-defined]
    worker._approval_querier.create_photo_approval.assert_not_awaited()  # type: ignore[attr-defined]
    assert _notified(worker) == []


@pytest.mark.asyncio
async def test_a_newcomer_on_a_photo_someone_has_hides_it_until_they_answer() -> None:
    sara, ali = uuid.uuid4(), uuid.uuid4()
    worker = _worker([(ali, 0.1), (None, 0)], on_photo=[sara])
    event = _event()

    await worker._handle_group_photo(event, [_face(0, 400), _face(1000, 60)])

    worker._photo_face_querier.create_face_match.assert_not_awaited()  # type: ignore[attr-defined]
    worker._approval_querier.create_photo_approval.assert_awaited_once_with(  # type: ignore[attr-defined]
        photo_id=event.photo_id, user_id=ali, decision="pending"
    )
    worker._photo_querier.update_photo_status.assert_awaited_once_with(  # type: ignore[attr-defined]
        id=event.photo_id, status="pending"
    )


@pytest.mark.asyncio
async def test_strangers_only_leaves_the_photo_pending() -> None:
    worker = _worker([(None, 0), (None, 0)])

    assert not await worker._handle_group_photo(
        _event(), [_face(0, 400), _face(1000, 60)]
    )

    worker._photo_querier.update_photo_status.assert_not_awaited()  # type: ignore[attr-defined]
    assert _notified(worker) == []


# --- photos analysed before the member joined -------------------------------


def _box(face_id: uuid.UUID, size: float | None) -> ListPhotoFaceBoxesRow:
    bbox = (
        None if size is None else json.dumps({"x1": 0, "y1": 0, "x2": size, "y2": size})
    )
    return ListPhotoFaceBoxesRow(id=face_id, bbox=bbox)


def _past_service(
    face: FindPastFacesForUserRow, boxes: list[ListPhotoFaceBoxesRow], on_photo=()
) -> PastPhotoMatchService:
    faces = MagicMock()
    faces.find_past_faces_for_user = MagicMock(side_effect=lambda **_: _aiter([face]))
    faces.list_photo_face_boxes = MagicMock(side_effect=lambda **_: _aiter(boxes))
    faces.list_members_on_photo = MagicMock(side_effect=lambda **_: _aiter(on_photo))
    faces.create_face_match = AsyncMock()
    faces.widen_face_search = AsyncMock()
    return PastPhotoMatchService(
        photo_face_querier=faces,
        photo_approval_querier=AsyncMock(),
        photo_querier=AsyncMock(),
        photo_review_querier=AsyncMock(),
        notification_service=AsyncMock(),
    )


def _past_face(distance: float) -> FindPastFacesForUserRow:
    return FindPastFacesForUserRow(
        photo_face_id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        distance=distance,
        faces_on_photo=3,
    )


@pytest.mark.asyncio
async def test_a_past_group_photo_of_the_member_in_front_is_theirs() -> None:
    face = _past_face(0.2)
    boxes = [
        _box(face.photo_face_id, 400),
        _box(uuid.uuid4(), 60),
        _box(uuid.uuid4(), 40),
    ]
    service = _past_service(face, boxes)
    user_id = uuid.uuid4()

    result = await service.match_user(user_id)

    assert result == PastPhotoMatches(own_photos=1, group_photos=0)
    service._faces.create_face_match.assert_awaited_once_with(  # type: ignore[attr-defined]
        photo_face_id=face.photo_face_id, user_id=user_id, confidence=0.2
    )
    service._photos.update_photo_status.assert_awaited_once_with(  # type: ignore[attr-defined]
        id=face.photo_id, status="approved"
    )
    service._approvals.create_photo_approval.assert_not_awaited()  # type: ignore[attr-defined]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("distance", "member_size", "on_photo"),
    [
        (0.4, 400, ()),  # weak match
        (0.2, 100, ()),  # in the background
        (0.2, 400, (uuid.uuid4(),)),  # someone else is on it
        (0.2, None, ()),  # no face box
    ],
)
async def test_other_past_group_photos_still_ask(
    distance: float, member_size: float | None, on_photo: tuple
) -> None:
    face = _past_face(distance)
    boxes = [_box(face.photo_face_id, member_size), _box(uuid.uuid4(), 400)]
    service = _past_service(face, boxes, on_photo)

    result = await service.match_user(uuid.uuid4())

    assert result == PastPhotoMatches(own_photos=0, group_photos=1)
    service._faces.create_face_match.assert_not_awaited()  # type: ignore[attr-defined]
