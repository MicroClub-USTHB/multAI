"""Face boxes are stored in pixels, so the worker records the size of the image
they were measured on, with the photo turned upright as it is displayed."""

import json
import uuid
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest
from PIL import Image

from app.service.face_embedding import (
    DetectedFace,
    FaceEmbeddingService,
    FaceImagePayload,
    decode_image,
)
from app.service.face_match import SingleFaceMatchService
from app.worker.photo_worker.main import PhotoWorker
from app.worker.photo_worker.schema.event import PhotoProcessEvent

EXIF_ORIENTATION = 0x0112
ROTATE_90_CW_TO_DISPLAY = 6

STORED = {
    "x1": 1.0,
    "y1": 2.0,
    "x2": 30.0,
    "y2": 40.0,
    "image_width": 300,
    "image_height": 200,
}


def _jpeg(width: int, height: int, orientation: int | None = None) -> FaceImagePayload:
    exif = Image.Exif()
    if orientation is not None:
        exif[EXIF_ORIENTATION] = orientation
    out = BytesIO()
    Image.new("RGB", (width, height)).save(out, format="JPEG", exif=exif)
    return FaceImagePayload(
        filename="a.jpg", content_type="image/jpeg", bytes=out.getvalue()
    )


def _face() -> DetectedFace:
    return DetectedFace(
        embedding=[0.1] * 512,
        bbox=(1.0, 2.0, 30.0, 40.0),
        image_width=300,
        image_height=200,
    )


def _event() -> PhotoProcessEvent:
    return PhotoProcessEvent(photo_id=uuid.uuid4(), image_ref="photos/a.jpg")


def _worker(
    face_querier: MagicMock, single_face_service: object = None
) -> PhotoWorker:
    return PhotoWorker(
        conn=MagicMock(),
        face_embedding_service=MagicMock(),
        single_face_service=single_face_service,  # type: ignore[arg-type]
        user_notification_service=MagicMock(),
        photo_face_querier=face_querier,
        photo_querier=MagicMock(),
    )


def test_a_sideways_photo_is_measured_upright() -> None:
    image = decode_image(_jpeg(300, 200, orientation=ROTATE_90_CW_TO_DISPLAY))

    assert image.shape[:2] == (300, 200)  # height, width


@pytest.mark.asyncio
async def test_detected_faces_carry_the_size_of_the_image() -> None:
    face = MagicMock(bbox=(1.0, 2.0, 30.0, 40.0), embedding=np.ones(512, np.float32))
    model = MagicMock()
    model.get = MagicMock(return_value=[face])
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    service.face_embedding = MagicMock(model=model)
    service.face_embedding.get_faces = MagicMock(side_effect=model.get)

    (detected,) = await service.detect_faces(_jpeg(300, 200))

    assert (detected.image_width, detected.image_height) == (300, 200)


@pytest.mark.asyncio
async def test_a_group_photo_box_is_stored_with_the_image_size() -> None:
    face_querier = MagicMock()
    face_querier.insert_photo_face_with_approval = AsyncMock(return_value=None)

    await _worker(face_querier)._handle_group_photo(_event(), [_face(), _face()])

    params = face_querier.insert_photo_face_with_approval.await_args.args[0]
    assert json.loads(params.bbox) == STORED


@pytest.mark.asyncio
async def test_a_single_face_box_is_stored_with_the_image_size() -> None:
    face_querier = MagicMock()
    face_querier.photo_faces_photo_exists = AsyncMock(return_value=1)
    face_querier.photo_faces_match_exists_for_photo = AsyncMock(return_value=None)
    face_querier.upsert_photo_face = AsyncMock()
    nobody = MagicMock()
    nobody.find_closest_user = AsyncMock(return_value=None)
    photo_querier = MagicMock()
    photo_querier.update_photo_status = AsyncMock()
    matcher = SingleFaceMatchService(
        conn=MagicMock(),
        photo_face_querier=face_querier,
        photo_querier=photo_querier,
        user_match_service=nobody,
        user_notification_service=MagicMock(),
    )

    await _worker(face_querier, matcher)._handle_single_face(_event(), _face())

    stored = face_querier.upsert_photo_face.await_args.kwargs["bbox"]
    assert json.loads(stored) == STORED
