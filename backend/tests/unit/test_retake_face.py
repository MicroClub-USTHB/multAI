"""POST /user/enroll/retake replaces the face and lets go of what the old one
picked; POST /user/enroll still refuses a member who already has a face."""

import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from fastapi import HTTPException
from app.router.mobile.enrollement import enroll_face, retake_face
from app.service.users import AuthService


def _container() -> MagicMock:
    @asynccontextmanager
    async def begin_nested():
        yield

    container = MagicMock()
    container.redis.set = AsyncMock(return_value=True)
    container.redis.eval = AsyncMock()
    container.redis.delete = AsyncMock()
    container.auth_service.check_rate_limit = AsyncMock()
    container.auth_service.add_embbed_user = AsyncMock(
        return_value=SimpleNamespace(id=uuid.uuid4())
    )
    container.past_photo_match_service.forget_user = AsyncMock()
    container.past_photo_match_service.match_user = AsyncMock()
    container.audit_service.create_record = AsyncMock()
    container.conn.begin_nested = begin_nested
    return container


def _files() -> list[MagicMock]:
    return [MagicMock() for _ in range(3)]


@pytest.mark.asyncio
async def test_retake_replaces_the_face_then_matches_again() -> None:
    container = _container()
    user = SimpleNamespace(user_id=uuid.uuid4())
    calls: list[str] = []
    container.past_photo_match_service.forget_user.side_effect = lambda *_: (
        calls.append("forget")
    )
    container.past_photo_match_service.match_user.side_effect = lambda *_, **__: (
        calls.append("match")
    )

    await retake_face(_files(), container, user)

    _, kwargs = container.auth_service.add_embbed_user.call_args
    assert kwargs["replace"] is True
    container.past_photo_match_service.forget_user.assert_awaited_once_with(
        user.user_id
    )
    assert calls == ["forget", "match"]
    metadata = container.audit_service.create_record.call_args.kwargs["metadata"]
    assert metadata["endpoint"] == "enroll_retake"


@pytest.mark.asyncio
async def test_first_enrolment_does_not_replace_or_forget() -> None:
    container = _container()

    await enroll_face(_files(), container, SimpleNamespace(user_id=uuid.uuid4()))

    _, kwargs = container.auth_service.add_embbed_user.call_args
    assert kwargs["replace"] is False
    container.past_photo_match_service.forget_user.assert_not_awaited()


async def _empty():
    return
    yield


@pytest.mark.asyncio
async def test_the_service_refuses_a_second_face_unless_replacing() -> None:
    enrolled = SimpleNamespace(face_embedding=[0.1])
    service = AuthService.__new__(AuthService)
    service.user_querier = MagicMock(
        get_user_by_id=AsyncMock(return_value=enrolled),
        get_user_by_id_for_update=AsyncMock(return_value=enrolled),
        set_user_embedding=AsyncMock(return_value=enrolled),
    )
    service.face_embedding_service = MagicMock(
        compute_average_embedding_stream=AsyncMock(return_value=[0.2, 0.3])
    )

    with pytest.raises(HTTPException):
        await service.add_embbed_user(uuid.uuid4(), _empty())
    assert await service.add_embbed_user(uuid.uuid4(), _empty(), replace=True)
    service.user_querier.set_user_embedding.assert_awaited_once()
