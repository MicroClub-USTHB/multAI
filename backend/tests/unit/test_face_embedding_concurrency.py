"""The shared face model is loaded once and inference never overlaps."""

import asyncio
import threading
import time
from io import BytesIO
from types import SimpleNamespace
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
        # A face with no embedding: keeps the upstream second look out of this test.
        return [SimpleNamespace(bbox=(0.0, 0.0, 1.0, 1.0), embedding=None)]


class _CountingFaceEmbedding:
    def __init__(self) -> None:
        self.model = _SlowModel()
        self.prepares = 0

    def prepare(self) -> None:
        self.prepares += 1
        time.sleep(0.01)


class _GateModel:
    """Blocks inside get() until released, to observe overlapping runs."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self.active = 0
        self.max_active = 0

    def get(self, image: Any) -> list[Any]:
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        self.entered.set()
        self.release.wait(5)
        self.active -= 1
        return [SimpleNamespace(bbox=(0.0, 0.0, 1.0, 1.0), embedding=None)]


class _GateFaceEmbedding:
    def __init__(self) -> None:
        self.model = _GateModel()

    def prepare(self) -> None:
        pass


def _payload() -> dict[str, Any]:
    out = BytesIO()
    Image.new("RGB", (32, 32), (200, 10, 10)).save(out, format="PNG")
    return {"filename": "x.png", "content_type": "image/png", "bytes": out.getvalue()}


def _service(fake: Any) -> FaceEmbeddingService:
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)
    service.face_embedding = fake
    service._inference_slot = None
    service._slot_loop = None
    return service


@pytest.mark.asyncio
async def test_concurrent_detection_prepares_once_and_serialises_inference() -> None:
    fake = _CountingFaceEmbedding()
    service = _service(fake)
    service._ready = False

    await asyncio.gather(*(service.detect_faces(_payload()) for _ in range(5)))  # type: ignore[arg-type]

    assert fake.prepares == 1
    assert fake.model.max_active == 1


@pytest.mark.asyncio
async def test_cancellation_keeps_the_slot_until_the_thread_ends() -> None:
    fake = _GateFaceEmbedding()
    service = _service(fake)
    service._ready = True

    first = asyncio.create_task(service.detect_faces(_payload()))  # type: ignore[arg-type]
    second: asyncio.Task[Any] | None = None
    try:
        assert await asyncio.to_thread(fake.model.entered.wait, 5)
        first.cancel()
        await asyncio.sleep(0.02)
        # A second cancellation while unwinding must not release the slot.
        first.cancel()
        second = asyncio.create_task(service.detect_faces(_payload()))  # type: ignore[arg-type]
        await asyncio.sleep(0.05)
        assert fake.model.max_active == 1
    finally:
        fake.model.release.set()

    with pytest.raises(asyncio.CancelledError):
        await first
    assert second is not None
    await asyncio.wait_for(second, 5)
    assert fake.model.max_active == 1
