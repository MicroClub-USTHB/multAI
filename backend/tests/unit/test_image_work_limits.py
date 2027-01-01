"""Decoded photos take tens of MB each, so only a few are worked on at once,
however many requests arrive together."""

import asyncio
import threading
import time
import uuid
from io import BytesIO
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image
from starlette.datastructures import Headers

from app.core import image_validation
from app.core.image_validation import MAX_CONCURRENT_DECODES, build_image_payload
from app.router.mobile import enrollement
from app.service.face_embedding import FaceEmbeddingService
from app.service.users import AuthService


class _Counter:
    """How many threads are inside at once."""

    def __init__(self) -> None:
        self.active = 0
        self.most = 0
        self._lock = threading.Lock()

    def run(self) -> None:
        with self._lock:
            self.active += 1
            self.most = max(self.most, self.active)
        time.sleep(0.02)
        with self._lock:
            self.active -= 1


def _png() -> bytes:
    out = BytesIO()
    Image.new("RGB", (128, 128), (200, 10, 10)).save(out, format="PNG")
    return out.getvalue()


def _upload() -> UploadFile:
    return UploadFile(
        BytesIO(_png()),
        filename="a.png",
        headers=Headers({"content-type": "image/png"}),
    )


async def test_only_a_few_uploads_are_decoded_at_once(monkeypatch) -> None:
    decoding = _Counter()
    monkeypatch.setattr(
        image_validation, "validate_dimensions", lambda contents: decoding.run()
    )

    await asyncio.gather(*(build_image_payload(_upload()) for _ in range(12)))

    assert decoding.most == MAX_CONCURRENT_DECODES == 2


async def test_avatars_are_shrunk_within_the_same_limit(monkeypatch) -> None:
    decoding = _Counter()

    def shrink(data: bytes, content_type: str, filename: str) -> tuple[bytes, str, str]:
        decoding.run()
        return data, content_type, filename

    monkeypatch.setattr(AuthService, "_shrink_avatar", staticmethod(shrink))
    monkeypatch.setattr("app.service.users.Bucket.put_bytes", AsyncMock())
    service = AuthService.__new__(AuthService)

    await asyncio.gather(
        *(
            service.upload_avatar_bytes(
                avatar_key="k", data=b"x", content_type="image/png", filename="a.png"
            )
            for _ in range(12)
        )
    )

    assert decoding.most == MAX_CONCURRENT_DECODES


class _Model:
    def __init__(self) -> None:
        self.running = _Counter()

    def get(self, image: Any) -> list[Any]:
        self.running.run()
        return []


class _FaceEmbedding:
    """Like the real one: no model until it is prepared."""

    def __init__(self) -> None:
        self.model: _Model | None = None
        self.prepared: _Model = _Model()

    def prepare(self) -> None:
        self.model = self.prepared


def _container(service: FaceEmbeddingService) -> MagicMock:
    container = MagicMock()
    container.auth_service.check_rate_limit = AsyncMock()
    container.face_embedding_service = service
    return container


async def _check(container: MagicMock) -> Any:
    return await enrollement.check_enroll_photo(
        file=_upload(), container=container, user=MagicMock(user_id=uuid.uuid4())
    )


async def test_photo_checks_run_the_model_one_at_a_time_and_read_when_their_turn_comes(
    monkeypatch,
) -> None:
    face = _FaceEmbedding()
    service = FaceEmbeddingService(face)  # type: ignore[arg-type]
    read = 0
    held_at_most = 0
    checked = 0
    build = enrollement.build_image_payload

    async def counted_build(file: UploadFile) -> Any:
        nonlocal read, held_at_most
        payload = await build(file)
        read += 1
        held_at_most = max(held_at_most, read - checked)
        return payload

    monkeypatch.setattr(enrollement, "build_image_payload", counted_build)

    async def check() -> Any:
        nonlocal checked
        result = await _check(_container(service))
        checked += 1
        return result

    results = await asyncio.gather(*(check() for _ in range(8)))

    # Also the first check after a start, before anything loaded the model.
    assert [r.reason for r in results] == ["no_face"] * 8
    assert face.prepared.running.most == 1
    assert held_at_most == 1


async def test_a_refused_photo_frees_its_turn() -> None:
    service = FaceEmbeddingService(_FaceEmbedding())  # type: ignore[arg-type]
    bad = SimpleNamespace(
        content_type="text/plain",
        headers={},
    )
    with pytest.raises(HTTPException):
        await enrollement.check_enroll_photo(
            file=bad,  # type: ignore[arg-type]
            container=_container(service),
            user=MagicMock(user_id=uuid.uuid4()),
        )

    result = await asyncio.wait_for(_check(_container(service)), 5)
    assert result.reason == "no_face"
