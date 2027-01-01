"""The browser sends the staff cookie from any microclub.info page, so a write
authenticated by it must also carry a header only the app's own origin can add."""

import re
import uuid
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.container import get_container
from app.core.config import settings
from app.deps.cookie_auth import STAFF_CSRF_HEADER_VALUE, get_staff_token
from app.main import add_cors, app

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
SIBLING = "https://hr.microclub.info"

STAFF_WRITES = sorted(
    (method, route.path)
    for route in app.routes
    if isinstance(route, APIRoute) and route.path.startswith(("/staff/", "/admin/"))
    for method in route.methods - SAFE_METHODS
)


def _dependants(dependant: Dependant) -> Iterator[Dependant]:
    yield dependant
    for sub in dependant.dependencies:
        yield from _dependants(sub)


@pytest.fixture
def container() -> Iterator[MagicMock]:
    """Accepts any staff cookie, as a Dev Lead."""
    c = MagicMock()
    c.mcdi_service.validate_token_cached = AsyncMock(
        return_value={
            "member": {"id": "1", "email": "lead@example.com"},
            "roles": [{"roleName": "Dev Leads"}],
        }
    )
    c.mcdi_service.logout = AsyncMock()
    c.staff_user_querier.get_staff_user_by_email = AsyncMock()
    c.staff_user_querier.upsert_staff_user_from_sso = AsyncMock()
    app.dependency_overrides[get_container] = lambda: c
    try:
        yield c
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(container: MagicMock) -> TestClient:
    client = TestClient(app, raise_server_exceptions=False)
    client.cookies.set("access_token", "staff-session")
    return client


@pytest.mark.parametrize(("method", "path"), STAFF_WRITES)
def test_a_staff_write_without_the_header_is_refused(
    client: TestClient, container: MagicMock, method: str, path: str
) -> None:
    url = re.sub(r"{[^}]+}", str(uuid.uuid4()), path)

    res = client.request(method, url)

    assert res.status_code == 403, f"{method} {path} accepts the cookie alone"
    assert "X-Requested-With" in res.json()["detail"]
    assert container.method_calls == []


def test_the_staff_cookie_is_only_read_through_the_guard() -> None:
    """Covers routes outside /staff and /admin too."""
    readers = {
        dependant.call
        for route in app.routes
        if isinstance(route, APIRoute)
        for dependant in _dependants(route.dependant)
        if any(param.alias == "access_token" for param in dependant.cookie_params)
    }

    assert readers == {get_staff_token}


def test_the_app_can_write_with_its_header(
    client: TestClient, container: MagicMock
) -> None:
    res = client.post(
        "/admin/auth/logout",
        headers={"X-Requested-With": STAFF_CSRF_HEADER_VALUE},
    )

    assert res.status_code == 204
    container.mcdi_service.logout.assert_awaited_once()


def test_reading_needs_no_header(client: TestClient, container: MagicMock) -> None:
    res = client.get("/admin/auth/me")

    assert res.status_code != 403
    container.mcdi_service.validate_token_cached.assert_awaited_once()


def test_another_origin_may_not_send_the_header() -> None:
    assert SIBLING not in settings.CORS_ORIGINS

    res = TestClient(app).options(
        "/staff/drive/disconnect",
        headers={
            "Origin": SIBLING,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-requested-with",
        },
    )

    assert res.status_code == 400
    assert "access-control-allow-origin" not in res.headers


def test_a_wildcard_origin_never_gets_credentials() -> None:
    api = FastAPI()
    add_cors(api, ["*"])

    res = TestClient(api).options(
        "/", headers={"Origin": SIBLING, "Access-Control-Request-Method": "POST"}
    )

    assert res.headers.get("access-control-allow-origin") != SIBLING
    assert "access-control-allow-credentials" not in res.headers
