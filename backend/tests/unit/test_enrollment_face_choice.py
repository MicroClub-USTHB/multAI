"""A selfie with somebody else in it enrolls the person in front, not whoever
the detector happens to list first."""

from io import BytesIO
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
from PIL import Image

from app.service.face_embedding import FaceEmbeddingService


def _selfie() -> dict[str, Any]:
    out = BytesIO()
    Image.new("RGB", (640, 640)).save(out, format="PNG")
    return {"filename": "me.png", "content_type": "image/png", "bytes": out.getvalue()}


def _face(box: tuple[float, float, float, float], value: float) -> MagicMock:
    return MagicMock(bbox=box, embedding=np.full(4, value, np.float32))


@pytest.mark.asyncio
async def test_the_largest_face_is_enrolled() -> None:
    passer_by = _face((10.0, 10.0, 60.0, 70.0), 1.0)
    member = _face((200.0, 150.0, 500.0, 560.0), 2.0)
    # Wider than the member's but flat: less of the picture.
    sliver = _face((0.0, 600.0, 400.0, 630.0), 3.0)
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    service.face_embedding = MagicMock()
    service.face_embedding.model.get = MagicMock(
        return_value=[passer_by, member, sliver]
    )

    embedding = await service.compute_average_embedding([_selfie()])  # type: ignore[list-item]

    assert embedding == [2.0, 2.0, 2.0, 2.0]
