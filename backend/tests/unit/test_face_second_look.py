"""A photo where no face is found is published to the whole event, so before
saying so the detector looks again: at a small size, where a face filling the
frame is found, and at a large one, a square at a time, for faces that are far
or cut off."""

import uuid
from io import BytesIO
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.service.face_embedding import FaceEmbeddingService
from app.worker.photo_worker.main import PhotoWorker
from app.worker.photo_worker.schema.event import PhotoProcessEvent

# Boxes in the pixels of a 3200 x 2000 photo.
CLOSE_UP = (100.0, 100.0, 3000.0, 1900.0)
FAR = (2600.0, 200.0, 2800.0, 440.0)
ON_A_SEAM = (2000.0, 200.0, 2200.0, 440.0)


class FakeDetector:
    """The InsightFace detector. The small look (the photo in the corner of
    an otherwise black square) finds ``close_ups``. A square of the large look
    finds whatever is painted white on it. Both in the square's own pixels."""

    def __init__(self, close_ups: tuple = (), square_score: float = 0.9) -> None:
        self.det_thresh = 0.5
        self.looks: list[tuple[int, int]] = []
        self._close_ups = close_ups
        self._square_score = square_score

    def detect(
        self, image: np.ndarray, input_size: tuple[int, int], metric: str
    ) -> tuple[np.ndarray, np.ndarray]:
        self.looks.append(input_size)
        if not image[-1, -1].any():
            # The small look has the 3200 px photo at a tenth of its size.
            rows = [(*(v / 10 for v in box), 0.8) for box in self._close_ups]
        else:
            ys, xs = np.nonzero(image[:, :, 0] > 200)
            white = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1) if len(xs) else ()
            rows = [(*white, self._square_score)] if white else []
        rows = [row for row in rows if row[4] >= self.det_thresh]
        return (
            np.array(rows, np.float32).reshape(-1, 5),
            np.zeros((len(rows), 5, 2), np.float32),
        )


def _service(
    detector: FakeDetector, first_look: list[Any] | None = None
) -> FaceEmbeddingService:
    def recognise(image: np.ndarray, face: Any) -> None:
        face.embedding = np.ones(512, np.float32)

    model = MagicMock()
    model.get.return_value = first_look or []
    model.det_model = detector
    model.models = {"detection": detector, "recognition": MagicMock(get=recognise)}
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    service.face_embedding = MagicMock(model=model)
    return service


def _photo(*white: tuple) -> dict[str, Any]:
    image = Image.new("RGB", (3200, 2000), "grey")
    for x1, y1, x2, y2 in white:
        ImageDraw.Draw(image).rectangle([x1, y1, x2 - 1, y2 - 1], fill="white")
    out = BytesIO()
    image.save(out, format="PNG")
    return {"filename": "a.png", "content_type": "image/png", "bytes": out.getvalue()}


async def _boxes(
    service: FaceEmbeddingService, *white: tuple
) -> list[tuple[float, ...]]:
    faces = await service.detect_faces(_photo(*white))  # type: ignore[arg-type]
    return [tuple(float(v) for v in face.bbox) for face in faces]


@pytest.mark.asyncio
async def test_a_face_filling_the_frame_is_found_on_a_second_look() -> None:
    detector = FakeDetector(close_ups=(CLOSE_UP,))

    assert await _boxes(_service(detector)) == [CLOSE_UP]
    # Only the input size of the usual pass: any other costs the worker memory
    # it does not have.
    assert detector.looks == [(640, 640)] * 7


@pytest.mark.asyncio
async def test_a_far_face_is_placed_in_the_photo_it_came_from() -> None:
    assert await _boxes(_service(FakeDetector()), FAR) == [FAR]


@pytest.mark.asyncio
async def test_the_second_look_accepts_a_less_certain_face() -> None:
    detector = FakeDetector(square_score=0.34)

    assert await _boxes(_service(detector), FAR) == [FAR]
    # The detector is shared by photos analysed at the same time.
    assert detector.det_thresh == 0.5


@pytest.mark.asyncio
async def test_a_face_on_two_squares_counts_once() -> None:
    assert await _boxes(_service(FakeDetector()), ON_A_SEAM) == [ON_A_SEAM]


@pytest.mark.asyncio
async def test_a_photo_with_nobody_stays_empty() -> None:
    assert await _boxes(_service(FakeDetector())) == []
    assert await _boxes(_service(FakeDetector(square_score=0.25)), FAR) == []


@pytest.mark.asyncio
async def test_no_second_look_when_the_first_finds_a_face() -> None:
    face = MagicMock(bbox=FAR, embedding=np.ones(512, np.float32))
    detector = FakeDetector(close_ups=(CLOSE_UP,))

    assert await _boxes(_service(detector, first_look=[face])) == [FAR]
    assert detector.looks == []


@pytest.mark.asyncio
async def test_the_first_check_does_not_look_again() -> None:
    detector = FakeDetector(close_ups=(CLOSE_UP,))
    service = _service(detector)

    assert await service.detect_faces(_photo(), look_again=False) == []  # type: ignore[arg-type]
    assert detector.looks == []


@pytest.mark.asyncio
async def test_a_face_found_on_the_second_look_keeps_the_photo_private() -> None:
    photos, single_face = AsyncMock(), AsyncMock()
    service = _service(FakeDetector(close_ups=(CLOSE_UP,)))
    worker = PhotoWorker(
        conn=AsyncMock(),
        face_embedding_service=service,
        single_face_service=single_face,
        user_notification_service=AsyncMock(),
        photo_face_querier=AsyncMock(),
        photo_querier=photos,
    )
    event = PhotoProcessEvent(
        photo_id=uuid.uuid4(), image_ref="minio://images/a.png", check=2
    )
    worker._publish_audit = AsyncMock()  # type: ignore[method-assign]

    analyzed = await PhotoWorker.analyze(
        event.model_dump_json().encode(),
        face_service=service,
        load_image=AsyncMock(return_value=_photo()),
    )
    assert analyzed is not None
    await worker.persist(analyzed)

    photos.update_photo_visibility.assert_not_awaited()
    single_face.process_detected_face.assert_awaited_once()
    # check=2 already failed the 640x640 first pass on check=1, so skip repeating it.
    service.face_embedding.model.get.assert_not_called()  # type: ignore[union-attr]
