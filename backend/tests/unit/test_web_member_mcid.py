"""Sign in with MCID from the PWA: a browser redirect to MCID and back."""

import uuid
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.container import get_container
from app.core.config import settings
from app.core.exceptions import AppException
from app.router.mobile.web_auth import MCDI_STATE_COOKIE, router
from app.schema.response.mobile.auth import MobileAuthResponse
from app.service.mcdi import McdiService

PREFIX = "/user"
DEVICE = {
    "physical_device_id": str(uuid.uuid4()),
    "device_name": "Chrome on Android",
    "device_type": "web",
}
MEMBER = {
    "id": "123456789012345678",
    "username": "sara_b",
    "preferredName": "Sara",
    "email": "sara@example.com",
    "isClubMember": True,
}


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.counts: dict[str, int] = {}

    async def set(self, key: str, value: str, expire: int | None = None) -> bool:
        self.data[key] = value
        return True

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def delete(self, key: str) -> int:
        return 1 if self.data.pop(key, None) is not None else 0

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> bool:
        return True


@pytest.fixture(autouse=True)
def mcid_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "MCDI_PROJECT_ID", "project-1")
    monkeypatch.setattr(settings, "MCDI_SERVER_ID", "server-1")
    monkeypatch.setattr(
        settings,
        "MCDI_REDIRECT_URI_MEMBER",
        "https://multai.test/api/user/auth/web/mcdi/callback",
    )
    monkeypatch.setattr(settings, "PWA_URL", "https://multai.test/app/")
    # In the browser the cookies are scoped under /api (Caddy's prefix); the
    # tests call the app directly, without it.
    monkeypatch.setattr(settings, "WEB_REFRESH_COOKIE_PATH", "/user/auth/web")


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def container(redis: FakeRedis) -> Any:
    c = MagicMock()
    c.redis = redis
    mcdi = McdiService()
    mcdi.exchange_code = AsyncMock(  # type: ignore[method-assign]
        return_value={"token": "mcid-session", "member": MEMBER}
    )
    mcdi.logout = AsyncMock(return_value=True)  # type: ignore[method-assign]
    c.mcdi_service = mcdi
    c.auth_service.mcid_login = AsyncMock(
        return_value=MobileAuthResponse(
            access_token="access-1",
            refresh_token="refresh-1",
            session_id=str(uuid.uuid4()),
            expires_in=900,
            user_id=uuid.uuid4(),
            is_new_user=True,
        )
    )
    c.audit_service.create_record = AsyncMock()
    return c


@pytest.fixture
def client(
    container: Any, redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> TestClient:
    monkeypatch.setattr("app.deps.rate_limit.RedisClient.get_instance", lambda: redis)
    app = FastAPI()
    app.include_router(router, prefix=PREFIX)
    app.dependency_overrides[get_container] = lambda: container
    return TestClient(app, base_url="https://testserver", follow_redirects=False)


def _start(client: TestClient) -> str:
    """Start a login and return the state MCID will be given."""
    res = client.get(f"{PREFIX}/auth/web/mcdi/login", params=DEVICE)
    assert res.status_code == 303
    return parse_qs(urlparse(res.headers["location"]).query)["state"][0]


def test_login_sends_the_browser_to_mcid_with_a_state(
    client: TestClient, redis: FakeRedis
) -> None:
    res = client.get(f"{PREFIX}/auth/web/mcdi/login", params=DEVICE)

    assert res.status_code == 303
    target = urlparse(res.headers["location"])
    query = parse_qs(target.query)
    assert target.path.endswith("/auth/sso/authorize")
    assert query["client_id"] == ["project-1"]
    assert query["server_id"] == ["server-1"]
    assert query["redirect_uri"] == [settings.MCDI_REDIRECT_URI_MEMBER]
    state = query["state"][0]
    cookie = res.headers["set-cookie"]
    assert f"{MCDI_STATE_COOKIE}={state}" in cookie
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert f"mcdi_member_login:{state}" in redis.data  # the device, for the callback


def test_a_member_comes_back_signed_in(client: TestClient, container: Any) -> None:
    state = _start(client)

    res = client.get(
        f"{PREFIX}/auth/web/mcdi/callback", params={"code": "c-1", "state": state}
    )

    assert res.status_code == 303
    assert res.headers["location"] == "https://multai.test/app/"
    cookies = res.headers.get_list("set-cookie")
    refresh = next(c for c in cookies if c.startswith(settings.WEB_REFRESH_COOKIE_NAME))
    assert f"{settings.WEB_REFRESH_COOKIE_NAME}=refresh-1" in refresh
    assert "HttpOnly" in refresh and "SameSite=strict" in refresh
    container.mcdi_service.exchange_code.assert_awaited_once_with(
        code="c-1", redirect_uri=settings.MCDI_REDIRECT_URI_MEMBER
    )
    member, device = container.auth_service.mcid_login.await_args.args[1:]
    assert member.discord_id == MEMBER["id"] and member.email == MEMBER["email"]
    assert str(device.physical_device_id) == DEVICE["physical_device_id"]
    container.mcdi_service.logout.assert_awaited_once_with("mcid-session")


def test_a_state_works_once(client: TestClient) -> None:
    state = _start(client)
    params = {"code": "c-1", "state": state}
    client.get(f"{PREFIX}/auth/web/mcdi/callback", params=params)
    client.cookies.set(MCDI_STATE_COOKIE, state)

    res = client.get(f"{PREFIX}/auth/web/mcdi/callback", params=params)

    assert res.headers["location"].endswith("login?mcid_error=expired")


def test_a_callback_from_another_browser_is_refused(
    client: TestClient, container: Any
) -> None:
    state = _start(client)
    client.cookies.clear()  # no state cookie: not the browser that started

    res = client.get(
        f"{PREFIX}/auth/web/mcdi/callback", params={"code": "c-1", "state": state}
    )

    assert res.headers["location"].endswith("login?mcid_error=expired")
    container.mcdi_service.exchange_code.assert_not_awaited()


def test_someone_outside_the_club_goes_back_to_sign_in(
    client: TestClient, container: Any
) -> None:
    container.mcdi_service.exchange_code.return_value = {
        "member": {**MEMBER, "isClubMember": False}
    }
    state = _start(client)

    res = client.get(
        f"{PREFIX}/auth/web/mcdi/callback", params={"code": "c-1", "state": state}
    )

    assert res.headers["location"].endswith("login?mcid_error=not_member")
    container.auth_service.mcid_login.assert_not_awaited()


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (AppException.forbidden("User is blocked"), "blocked"),
        (AppException.bad_request("no email"), "no_email"),
        (AppException.conflict("linked"), "email_taken"),
    ],
)
def test_a_refused_sign_in_says_why(
    client: TestClient, container: Any, error: Exception, reason: str
) -> None:
    container.auth_service.mcid_login.side_effect = error
    state = _start(client)

    res = client.get(
        f"{PREFIX}/auth/web/mcdi/callback", params={"code": "c-1", "state": state}
    )

    assert res.headers["location"].endswith(f"login?mcid_error={reason}")
    assert settings.WEB_REFRESH_COOKIE_NAME not in res.headers.get("set-cookie", "")


def test_a_member_who_cancels_at_mcid_goes_back_to_sign_in(client: TestClient) -> None:
    res = client.get(
        f"{PREFIX}/auth/web/mcdi/callback", params={"error": "access_denied"}
    )

    assert res.headers["location"].endswith("login?mcid_error=cancelled")


def test_login_without_the_member_redirect_uri_configured_says_so(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "MCDI_REDIRECT_URI_MEMBER", "")

    res = client.get(f"{PREFIX}/auth/web/mcdi/login", params=DEVICE)

    assert res.headers["location"].endswith("login?mcid_error=unavailable")
