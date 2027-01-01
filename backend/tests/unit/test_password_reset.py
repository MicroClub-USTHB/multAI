"""Issue #142: forgotten password, code -> reset token -> new password."""

import uuid
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.container import Container
from app.core.config import settings
from app.infra.redis import RedisClient
from app.service import password_reset as module
from app.service.password_reset import PasswordResetService


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def set(self, key: str, value: str, expire: int | None = None, **_: Any) -> bool:
        self.data[key] = value
        return True

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def delete(self, key: str) -> int:
        return 1 if self.data.pop(key, None) is not None else 0

    async def incr(self, key: str) -> int:
        self.data[key] = str(int(self.data.get(key, "0")) + 1)
        return int(self.data[key])

    async def expire(self, key: str, seconds: int) -> bool:
        return True


class FakeUsers:
    def __init__(self, user: Any) -> None:
        self.user = user
        self.new_hash: str | None = None

    async def get_user_by_email(self, *, email: str) -> Any:
        return self.user if self.user and self.user.email == email else None

    async def update_user_password(self, *, hashed_password: str, id: uuid.UUID) -> Any:
        self.new_hash = hashed_password
        return self.user


class FakeSessions:
    def __init__(self) -> None:
        self.cleared = False

    async def list_sessions_by_user(self, *, user_id: uuid.UUID):  # type: ignore[no-untyped-def]
        for sid in (uuid.uuid4(), uuid.uuid4()):
            yield SimpleNamespace(id=sid)

    async def delete_all_user_sessions(self, *, user_id: uuid.UUID) -> None:
        self.cleared = True


@pytest.fixture
def setup(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    sent: list[bytes] = []

    async def publish(subject: str, payload: bytes) -> None:
        sent.append(payload)

    async def drop_cache(redis: Any, sid: Any) -> None:
        return None

    monkeypatch.setattr(module.NatsClient, "js_publish", publish)
    monkeypatch.setattr(module.SessionService, "delete_session_cache", drop_cache)
    user = SimpleNamespace(id=uuid.uuid4(), email="a@b.co", hashed_password="x", blocked=False)
    users, sessions, redis = FakeUsers(user), FakeSessions(), FakeRedis()
    service = PasswordResetService(
        user_querier=users, session_querier=sessions, redis=redis  # type: ignore[arg-type]
    )
    return service, users, sessions, redis, sent


async def test_full_flow_changes_password_and_signs_out(setup) -> None:  # type: ignore[no-untyped-def]
    service, users, sessions, redis, sent = setup
    await service.request_code("a@b.co")
    assert sent and b"password_reset" in sent[0]
    code = redis.data[module._code_key("a@b.co")]
    token = await service.verify_code("a@b.co", code)
    await service.reset(token, "NewPass1!")
    assert users.new_hash and users.new_hash != "NewPass1!"
    assert sessions.cleared
    with pytest.raises(HTTPException):  # a token works once
        await service.reset(token, "Again1!x")


@pytest.mark.parametrize(
    ("environment", "fixed_code"),
    [("production", "000000"), ("dev", "")],
    ids=["OTP_FIXED_CODE", "dev-bypass"],
)
async def test_registration_fixed_codes_do_not_reset_passwords(
    setup, monkeypatch: pytest.MonkeyPatch, environment: str, fixed_code: str  # type: ignore[no-untyped-def]
) -> None:
    _, users, sessions, redis, sent = setup
    monkeypatch.setattr(settings, "environment", environment)
    monkeypatch.setattr(settings, "OTP_FIXED_CODE", fixed_code)
    monkeypatch.setattr(module.secrets, "choice", lambda _: "7")
    monkeypatch.setattr(RedisClient, "get_instance", lambda: redis)
    # Built by the container, as the API does it: that is what handed the code over.
    service = Container(MagicMock(), face_embedding_service=MagicMock()).password_reset_service
    service.user_querier, service.session_querier = users, sessions

    await service.request_code("a@b.co")

    assert len(sent) == 1 and b'"otp": "777777"' in sent[0]
    with pytest.raises(HTTPException):
        await service.verify_code("a@b.co", "000000")
    assert await service.verify_code("a@b.co", "777777")


async def test_unknown_address_sends_nothing(setup) -> None:  # type: ignore[no-untyped-def]
    service, _, _, redis, sent = setup
    await service.request_code("nobody@b.co")
    assert not sent and not redis.data


async def test_five_wrong_codes_burn_the_code(setup) -> None:  # type: ignore[no-untyped-def]
    service, _, _, redis, _ = setup
    await service.request_code("a@b.co")
    for _ in range(5):
        with pytest.raises(HTTPException):
            await service.verify_code("a@b.co", "000000")
    assert module._code_key("a@b.co") not in redis.data
