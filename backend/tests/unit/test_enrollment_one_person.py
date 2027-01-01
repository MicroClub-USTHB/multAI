"""Sign-up photos must all show one person: averaged, three strangers make a
face that finds all three in event photos (issue #246)."""

from io import BytesIO
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi import HTTPException
from PIL import Image

from app.core.config import settings
from app.service.face_embedding import FaceEmbeddingService


def _selfie() -> dict[str, Any]:
    out = BytesIO()
    Image.new("RGB", (640, 640)).save(out, format="PNG")
    return {"filename": "me.png", "content_type": "image/png", "bytes": out.getvalue()}


def _person(axis: int) -> np.ndarray:
    """Different people's faces are about orthogonal (cosine distance 1)."""
    return np.eye(8, dtype=np.float32)[axis]


def _like(face: np.ndarray, distance: float, axis: int = 7) -> np.ndarray:
    """Another photo of `face`, that far from it, not a unit vector (the model's
    embeddings are not)."""
    cos = 1 - distance
    return 20 * (cos * face + np.sqrt(1 - cos**2) * _person(axis))


async def _enroll(*embeddings: np.ndarray) -> list[float]:
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    service.face_embedding = MagicMock()
    service.face_embedding.model.get = MagicMock(
        side_effect=[
            [MagicMock(bbox=(0.0, 0.0, 500.0, 500.0), embedding=e)] for e in embeddings
        ]
    )
    return await service.compute_average_embedding([_selfie() for _ in embeddings])  # type: ignore[misc]


ALICE, BOB, CAROL = _person(0), _person(1), _person(2)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "faces",
    [
        (ALICE, BOB, CAROL),
        (ALICE, _like(ALICE, 0.3), BOB),
        (BOB, ALICE, _like(ALICE, 0.3)),
        (ALICE, _like(ALICE, 0.3), _like(ALICE, 0.4, axis=6), BOB, _like(BOB, 0.3)),
    ],
    ids=[
        "three people",
        "odd one last",
        "odd one first",
        "three of one, two of another",
    ],
)
async def test_photos_of_different_people_are_refused(faces: tuple) -> None:
    with pytest.raises(HTTPException) as refused:
        await _enroll(*faces)

    assert refused.value.status_code == 400
    assert "same person" in refused.value.detail
    assert "Retake" in refused.value.detail


@pytest.mark.asyncio
async def test_one_persons_angles_are_accepted_and_averaged() -> None:
    # A hard set: each turn is 0.5 from the front, 0.75 from the other one.
    faces = (20 * ALICE, _like(ALICE, 0.5), _like(ALICE, 0.5, axis=6))

    embedding = await _enroll(*faces)

    assert embedding == pytest.approx(np.mean(faces, axis=0).tolist())


@pytest.mark.asyncio
async def test_the_distance_is_a_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    faces = (ALICE, _like(ALICE, 0.6))
    monkeypatch.setattr(settings, "ENROLLMENT_SAME_PERSON_MAX_DISTANCE", 0.5)

    with pytest.raises(HTTPException):
        await _enroll(*faces)

    monkeypatch.setattr(settings, "ENROLLMENT_SAME_PERSON_MAX_DISTANCE", 0.7)
    assert await _enroll(*faces)
