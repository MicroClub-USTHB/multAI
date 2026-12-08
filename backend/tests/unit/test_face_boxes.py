"""Stored pixel boxes become fractions of the photo, and a member is told which
face is theirs without learning anything about the others."""

import json
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.schema.response.face_box import FaceBox
from app.service.face_boxes import FaceBoxService, normalise_box
from app.worker.photo_worker.settings import settings as worker_settings


def _bbox(
    x1: float = 30,
    y1: float = 40,
    x2: float = 60,
    y2: float = 80,
    width: int = 300,
    height: int = 200,
) -> str:
    return json.dumps(
        {
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "image_width": width,
            "image_height": height,
        }
    )


UNSIZED = '{"x1": 1, "y1": 2, "x2": 3, "y2": 4}'


def _row(
    photo_id: uuid.UUID,
    *,
    linked: bool = False,
    asked: bool = False,
    distance: float = 2.0,
    bbox: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        photo_id=photo_id,
        bbox=_bbox() if bbox is None else bbox,
        is_linked=linked,
        was_asked=asked,
        distance=distance,
    )


def _querier(rows: list[SimpleNamespace]) -> MagicMock:
    async def stream(**_: object):
        for row in rows:
            yield row

    querier = MagicMock()
    querier.list_face_boxes_for_photos = MagicMock(side_effect=stream)
    querier.list_face_boxes_for_member = MagicMock(side_effect=stream)
    return querier


async def _flags(*faces: dict) -> list[bool]:
    photo_id = uuid.uuid4()
    service = FaceBoxService(
        photo_face_querier=_querier([_row(photo_id, **face) for face in faces])
    )
    boxes = await service.for_member(user_id=uuid.uuid4(), photo_ids=[photo_id])
    return [box.is_me for box in boxes[photo_id]]


def test_a_box_is_a_fraction_of_the_image() -> None:
    assert normalise_box(_bbox()) == FaceBox(x1=0.1, y1=0.2, x2=0.2, y2=0.4)


def test_a_box_past_the_edges_stays_on_the_photo() -> None:
    box = normalise_box(_bbox(x1=-12.5, y1=-1, x2=330, y2=240))

    assert box == FaceBox(x1=0.0, y1=0.0, x2=1.0, y2=1.0)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "not json",
        "[1, 2]",
        UNSIZED,
        _bbox(width=0),
        _bbox(height=0),
        '{"x1": "a", "y1": 2, "x2": 3, "y2": 4, "image_width": 9, "image_height": 9}',
    ],
)
def test_a_box_that_cannot_be_placed_is_left_out(raw: str | None) -> None:
    assert normalise_box(raw) is None


@pytest.mark.asyncio
async def test_no_photos_means_no_query() -> None:
    querier = _querier([])
    service = FaceBoxService(photo_face_querier=querier)

    assert await service.for_staff([]) == {}
    assert await service.for_member(user_id=uuid.uuid4(), photo_ids=[]) == {}
    querier.list_face_boxes_for_photos.assert_not_called()
    querier.list_face_boxes_for_member.assert_not_called()


@pytest.mark.asyncio
async def test_staff_boxes_are_grouped_by_photo() -> None:
    first, second = uuid.uuid4(), uuid.uuid4()
    querier = _querier(
        [_row(first), _row(first, bbox=_bbox(x1=150, x2=180)), _row(second)]
    )

    boxes = await FaceBoxService(photo_face_querier=querier).for_staff(
        [first, second]
    )

    assert [box.x1 for box in boxes[first]] == [0.1, 0.5]
    assert len(boxes[second]) == 1
    assert "is_me" not in boxes[first][0].model_dump()


@pytest.mark.asyncio
async def test_the_linked_face_is_the_members_own() -> None:
    flags = await _flags(
        {"linked": True, "distance": 0.45}, {"linked": False, "distance": 0.1}
    )

    assert flags == [True, False]


@pytest.mark.asyncio
async def test_a_group_photo_flags_the_face_closest_to_the_member() -> None:
    flags = await _flags(
        {"asked": True, "distance": 0.45}, {"asked": True, "distance": 0.2}
    )

    assert flags == [False, True]


@pytest.mark.asyncio
async def test_a_face_exactly_at_the_threshold_counts_as_in_the_worker() -> None:
    flags = await _flags(
        {"asked": True, "distance": worker_settings.similarity_threshold}
    )

    assert flags == [True]


@pytest.mark.asyncio
async def test_a_group_photo_flags_nobody_beyond_the_threshold() -> None:
    flags = await _flags(
        {"asked": True, "distance": 0.9}, {"asked": True, "distance": 0.7}
    )

    assert flags == [False, False]


@pytest.mark.asyncio
async def test_a_photo_the_member_is_not_tied_to_flags_nobody() -> None:
    assert await _flags({"distance": 0.1}) == [False]


@pytest.mark.asyncio
async def test_an_unplaceable_own_face_does_not_pass_the_flag_on() -> None:
    flags = await _flags(
        {"asked": True, "distance": 0.2, "bbox": UNSIZED},
        {"asked": True, "distance": 0.4},
    )

    assert flags == [False]
