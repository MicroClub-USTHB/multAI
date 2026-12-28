"""Routes a member deletes their account or their face through."""

import uuid
from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.container import get_container
from app.core.config import settings
from app.core.exceptions import AppException
from app.deps.token_auth import MobileUserSchema, get_current_mobile_user
from app.main import app
from app.router.mobile.web_auth import CSRF_HEADER_VALUE

CSRF = {"X-Requested-With": CSRF_HEADER_VALUE}
MEMBER = MobileUserSchema(
    user_id=uuid.uuid4(), email="sara@example.com", session_id=uuid.uuid4()
)


@pytest.fixture
def container() -> Iterator[Any]:
    c = MagicMock()
    c.redis.exists = AsyncMock(return_value=False)
    c.auth_service.check_rate_limit = AsyncMock()
    c.account_deletion_service = AsyncMock()
    app.dependency_overrides[get_container] = lambda: c
    app.dependency_overrides[get_current_mobile_user] = lambda: MEMBER
    try:
        yield c
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(container: Any) -> TestClient:
    return TestClient(app)


def test_deleting_the_account_ends_the_browser_session(
    client: TestClient, container: Any
) -> None:
    res = client.post(
        "/user/auth/web/delete-account", json={"password": "secret"}, headers=CSRF
    )

    assert res.status_code == 200
    service = container.account_deletion_service
    service.check_password.assert_awaited_once_with(MEMBER.user_id, "secret")
    service.delete_account.assert_awaited_once_with(MEMBER.user_id)
    cookie = res.headers["set-cookie"]
    assert cookie.startswith(f'{settings.WEB_REFRESH_COOKIE_NAME}=""')
    assert "Max-Age=0" in cookie


def test_another_site_cannot_delete_the_account(
    client: TestClient, container: Any
) -> None:
    res = client.post("/user/auth/web/delete-account", json={})

    assert res.status_code == 403
    container.account_deletion_service.delete_account.assert_not_awaited()


def test_a_wrong_password_deletes_nothing(client: TestClient, container: Any) -> None:
    service = container.account_deletion_service
    service.check_password.side_effect = AppException.forbidden("Wrong password")

    res = client.post("/user/auth/me/delete", json={"password": "nope"})

    assert (res.status_code, res.json()["detail"]) == (403, "Wrong password")
    service.delete_account.assert_not_awaited()


def test_password_guesses_are_limited(client: TestClient, container: Any) -> None:
    container.auth_service.check_rate_limit.side_effect = AppException.too_many_requests(
        "Too many requests"
    )

    res = client.post("/user/auth/me/delete", json={"password": "nope"})

    assert res.status_code == 429
    container.account_deletion_service.check_password.assert_not_awaited()


def test_the_face_is_not_removed_while_one_is_being_saved(
    client: TestClient, container: Any
) -> None:
    container.redis.exists.return_value = True
    assert client.delete("/user/enroll").status_code == 409
    container.account_deletion_service.delete_face.assert_not_awaited()

    container.redis.exists.return_value = False
    assert client.delete("/user/enroll").status_code == 200
    container.account_deletion_service.delete_face.assert_awaited_once_with(
        MEMBER.user_id
    )
