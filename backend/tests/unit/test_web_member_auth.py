"""Member auth for the PWA: the refresh token travels only in an httpOnly cookie."""

import uuid
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.container import get_container
from app.core.config import settings
from app.core.exceptions import AppException
from app.deps.token_auth import MobileUserSchema, get_current_mobile_user
from app.router.mobile.web_auth import CSRF_HEADER_VALUE, router
from app.schema.response.mobile.auth import MobileAuthResponse, RegisterPendingResponse

COOKIE = settings.WEB_REFRESH_COOKIE_NAME
PREFIX = "/user"
CSRF = {"X-Requested-With": CSRF_HEADER_VALUE}

LOGIN_BODY = {
    "email": "member@example.com",
    "password": "ValidPass@123",
    "device_name": "Chrome on Android",
    "device_type": "web",
    "physical_device_id": str(uuid.uuid4()),
}


class _MemoryRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> bool:
        return True


def _auth_result(refresh: str = "refresh-1") -> MobileAuthResponse:
    return MobileAuthResponse(
        access_token="access-1",
        refresh_token=refresh,
        session_id=str(uuid.uuid4()),
        expires_in=900,
        user_id=uuid.uuid4(),
    )


@pytest.fixture
def container() -> Any:
    c = MagicMock()
    c.redis = MagicMock()
    c.auth_service = MagicMock()
    c.auth_service.mobile_login = AsyncMock(return_value=_auth_result())
    c.auth_service.mobile_register = AsyncMock()
    c.auth_service.verify_mobile_register = AsyncMock(return_value=_auth_result())
    c.auth_service.refresh_token = AsyncMock(return_value=_auth_result("refresh-2"))
    c.auth_service.logout = AsyncMock(return_value={"message": "Logged out"})
    c.audit_service = MagicMock()
    c.audit_service.create_record = AsyncMock()
    return c


@pytest.fixture
def client(container: Any, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(
        "app.deps.rate_limit.RedisClient.get_instance", lambda: _memory_redis
    )
    _memory_redis.counts.clear()
    app = FastAPI()
    app.include_router(router, prefix=PREFIX)
    app.dependency_overrides[get_container] = lambda: container
    app.dependency_overrides[get_current_mobile_user] = lambda: MobileUserSchema(
        user_id=uuid.uuid4(), email="member@example.com", session_id=uuid.uuid4()
    )
    # The cookie path is the browser-facing one (/api/...); requests in tests hit
    # /user/... directly, so let the test client send it everywhere.
    monkeypatch.setattr(settings, "WEB_REFRESH_COOKIE_PATH", "/")
    return TestClient(app)


_memory_redis = _MemoryRedis()


def test_login_sets_httponly_cookie_and_hides_refresh_token(client: TestClient) -> None:
    res = client.post(f"{PREFIX}/auth/web/login", json=LOGIN_BODY)

    assert res.status_code == 200
    body = res.json()
    assert body["access_token"] == "access-1"
    assert "refresh_token" not in body
    set_cookie = res.headers["set-cookie"]
    assert f"{COOKIE}=refresh-1" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=strict" in set_cookie


def test_register_pending_otp_sets_no_cookie(
    client: TestClient, container: Any
) -> None:
    container.auth_service.mobile_register.return_value = RegisterPendingResponse(
        message="OTP sent", status="pending", email="member@example.com"
    )

    res = client.post(f"{PREFIX}/auth/web/register", json=LOGIN_BODY)

    assert res.status_code == 200
    assert res.json()["status"] == "pending"
    assert "set-cookie" not in res.headers


def test_register_verify_sets_cookie(client: TestClient) -> None:
    res = client.post(
        f"{PREFIX}/auth/web/register/verify", json={**LOGIN_BODY, "otp": "123456"}
    )

    assert res.status_code == 200
    assert "refresh_token" not in res.json()
    assert f"{COOKIE}=refresh-1" in res.headers["set-cookie"]


def test_refresh_rotates_cookie(client: TestClient, container: Any) -> None:
    client.cookies.set(COOKIE, "refresh-1")

    res = client.post(f"{PREFIX}/auth/web/refresh", headers=CSRF)

    assert res.status_code == 200
    container.auth_service.refresh_token.assert_awaited_once_with(
        container.redis, "refresh-1"
    )
    assert f"{COOKIE}=refresh-2" in res.headers["set-cookie"]


def test_refresh_requires_csrf_header(client: TestClient, container: Any) -> None:
    client.cookies.set(COOKIE, "refresh-1")

    res = client.post(f"{PREFIX}/auth/web/refresh")

    assert res.status_code == 403
    container.auth_service.refresh_token.assert_not_awaited()


def test_refresh_without_cookie_is_401(client: TestClient) -> None:
    res = client.post(f"{PREFIX}/auth/web/refresh", headers=CSRF)

    assert res.status_code == 401


def test_refresh_with_dead_token_clears_cookie(
    client: TestClient, container: Any
) -> None:
    container.auth_service.refresh_token.side_effect = AppException.unauthorized(
        "Invalid refresh token"
    )
    client.cookies.set(COOKIE, "stale")

    res = client.post(f"{PREFIX}/auth/web/refresh", headers=CSRF)

    assert res.status_code == 401
    assert res.json() == {"detail": "Invalid refresh token"}
    set_cookie = res.headers["set-cookie"]
    assert f'{COOKIE}=""' in set_cookie
    assert "Max-Age=0" in set_cookie


def test_logout_clears_cookie(client: TestClient, container: Any) -> None:
    client.cookies.set(COOKIE, "refresh-1")

    res = client.post(f"{PREFIX}/auth/web/logout", headers=CSRF)

    assert res.status_code == 200
    container.auth_service.logout.assert_awaited_once()
    assert "Max-Age=0" in res.headers["set-cookie"]


def test_logout_requires_csrf_header(client: TestClient, container: Any) -> None:
    res = client.post(f"{PREFIX}/auth/web/logout")

    assert res.status_code == 403
    container.auth_service.logout.assert_not_awaited()
