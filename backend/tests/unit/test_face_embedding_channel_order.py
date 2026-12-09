"""The InsightFace models convert BGR to RGB themselves: they must be given the
image in BGR, as cv2.imdecode returns it, never already converted to RGB."""

from io import BytesIO
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
from PIL import Image

from app.service.face_embedding import FaceEmbeddingService

RED = (230, 20, 20)  # RGB


def _red_png() -> dict[str, Any]:
    out = BytesIO()
    Image.new("RGB", (64, 48), RED).save(out, format="PNG")
    return {"filename": "red.png", "content_type": "image/png", "bytes": out.getvalue()}


def _service(seen: list[np.ndarray]) -> FaceEmbeddingService:
    face = MagicMock(bbox=(1.0, 2.0, 30.0, 40.0), embedding=np.ones(512, np.float32))
    model = MagicMock()
    model.get = MagicMock(side_effect=lambda image: seen.append(image) or [face])
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    service.face_embedding = MagicMock(model=model)
    service.face_embedding.get_faces = MagicMock(side_effect=model.get)
    return service


def _assert_bgr(image: np.ndarray) -> None:
    blue, green, red = image[10, 10]
    assert (red, green, blue) == RED


@pytest.mark.asyncio
async def test_event_photos_reach_the_model_in_bgr() -> None:
    seen: list[np.ndarray] = []

    faces = await _service(seen).detect_faces(_red_png())  # type: ignore[arg-type]

    assert len(faces) == 1
    (image,) = seen
    _assert_bgr(image)


@pytest.mark.asyncio
async def test_enrolment_selfies_reach_the_model_in_bgr() -> None:
    seen: list[np.ndarray] = []

    await _service(seen).compute_average_embedding([_red_png()])  # type: ignore[list-item]

    (image,) = seen
    _assert_bgr(image)


@pytest.mark.asyncio
async def test_event_embeddings_reach_the_model_in_bgr() -> None:
    seen: list[np.ndarray] = []

    await _service(seen).compute_event_embedding([_red_png()])  # type: ignore[list-item]

    (image,) = seen
    _assert_bgr(image)
