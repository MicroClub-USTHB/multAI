import uuid
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest
from fastapi import HTTPException
from PIL import Image

from app.deps import token_auth
from app.service.face_embedding import FaceEmbeddingService


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def exists(self, key: str) -> bool:
        return key in self.data

    async def set(self, key: str, value: str, expire: int | None = None) -> None:
        self.data[key] = value


def _container(face_embedding: object) -> MagicMock:
    container = MagicMock()
    container.auth_service.user_querier.get_user_by_id = AsyncMock(
        return_value=SimpleNamespace(face_embedding=face_embedding)
    )
    return container


async def test_enrolled_user_hits_the_database_only_once() -> None:
    container = _container([0.1] * 512)
    user = SimpleNamespace(user_id=uuid.uuid4())
    with patch.object(token_auth.RedisClient, "get_instance", return_value=FakeRedis()):
        for _ in range(5):
            assert await token_auth.require_onboarded_mobile_user(user, container) is user
    assert container.auth_service.user_querier.get_user_by_id.await_count == 1


async def test_not_enrolled_is_never_cached() -> None:
    container = _container(None)
    user = SimpleNamespace(user_id=uuid.uuid4())
    with patch.object(token_auth.RedisClient, "get_instance", return_value=FakeRedis()):
        for _ in range(3):
            with pytest.raises(HTTPException) as exc:
                await token_auth.require_onboarded_mobile_user(user, container)
            assert exc.value.status_code == 403
    assert container.auth_service.user_querier.get_user_by_id.await_count == 3


def test_threaded_decode_is_pixel_identical_to_the_old_inline_decode() -> None:
    out = BytesIO()
    rng = np.random.default_rng(0)
    Image.fromarray(rng.integers(0, 255, (900, 1200, 3), dtype=np.uint8)).save(
        out, format="JPEG"
    )
    payload = {"filename": "x.jpg", "content_type": "image/jpeg", "bytes": out.getvalue()}
    service = FaceEmbeddingService.__new__(FaceEmbeddingService)

    old = cv2.cvtColor(service._decode_image(payload), cv2.COLOR_BGR2RGB)  # type: ignore[arg-type]
    new = service._decode_rgb(payload)  # type: ignore[arg-type]
    assert np.array_equal(old, new)
