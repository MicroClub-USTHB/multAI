"""The shared face model is loaded once and inference never overlaps."""

import asyncio
import time
from io import BytesIO
from typing import Any

import pytest
from PIL import Image

from app.service.face_embedding import FaceEmbeddingService


class _SlowModel:
    def __init__(self) -> None:
        self.active = 0
        self.max_active = 0

    def get(self, image: Any) -> list[Any]:
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        time.sleep(0.05)
        self.active -= 1
        return []


class _CountingFaceEmbedding:
    def __init__(self) -> None:
        self.model = _SlowModel()
        self.prepares = 0

    def prepare(self) -> None:
        self.prepares += 1
        time.sleep(0.01)


def _payload() -> dict[str, Any]:
    out = BytesIO()
    Image.new("RGB", (32, 32), (200, 10, 10)).save(out, format="PNG")
    return {"filename": "x.png", "content_type": "image/png", "bytes": out.getvalue()}


@pytest.mark.asyncio
async def test_concurrent_detection_prepares_once_and_serialises_inference() -> None:
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    fake = _CountingFaceEmbedding()
    service.face_embedding = fake  # type: ignore[assignment]
    service._ready = False
    service._inference_slot = None
    service._slot_loop = None

    await asyncio.gather(
        *(service.detect_faces(_payload()) for _ in range(5))  # type: ignore[arg-type]
    )

    assert fake.prepares == 1
    assert fake.model.max_active == 1
