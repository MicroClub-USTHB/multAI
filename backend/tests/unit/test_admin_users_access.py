"""Member management under /admin/users is for admins only."""

import datetime
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.container import get_container
from app.deps.cookie_auth import get_current_staff_user
from app.main import app
from db.generated.models import StaffRole, StaffUser

MEMBER_ID = uuid.uuid4()

ROUTES = [
    ("post", "/admin/users/", {"email": "new@example.com", "password": "LongEnough1!"}),
    ("get", "/admin/users/", None),
    ("get", f"/admin/users/{MEMBER_ID}", None),
    ("put", f"/admin/users/{MEMBER_ID}", {"email": "other@example.com"}),
    ("delete", f"/admin/users/{MEMBER_ID}", None),
    ("post", f"/admin/users/{MEMBER_ID}/block", None),
    ("post", f"/admin/users/{MEMBER_ID}/unblock", None),
]


class RecordingAuthService:
    """Records the calls that get past authorization, then stops the request."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattr__(self, name: str) -> Any:
        async def record(*args: Any, **kwargs: Any) -> None:
            self.calls.append(name)
            raise RuntimeError("stop after authorization")

        return record


class FakeContainer:
    def __init__(self) -> None:
        self.redis = object()
        self.auth_service = RecordingAuthService()
        self.account_deletion_service = self.auth_service


def staff(role: StaffRole) -> StaffUser:
    now = datetime.datetime.now(datetime.UTC)
    return StaffUser(
        id=uuid.uuid4(),
        email=f"{role.value}@example.com",
        role=role.value,
        created_at=now,
        updated_at=now,
        password="",
    )


@pytest.fixture
def container() -> Iterator[FakeContainer]:
    fake = FakeContainer()
    app.dependency_overrides[get_container] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.clear()


def call(role: StaffRole, method: str, path: str, body: Any) -> int:
    app.dependency_overrides[get_current_staff_user] = lambda: staff(role)
    client = TestClient(app, raise_server_exceptions=False)
    return client.request(method, path, json=body).status_code


@pytest.mark.parametrize("role", [StaffRole.MULTI, StaffRole.MULTI_TEAM_LEAD])
@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_non_admin_staff_cannot_manage_members(
    container: FakeContainer, role: StaffRole, method: str, path: str, body: Any
) -> None:
    assert call(role, method, path, body) == 403
    assert container.auth_service.calls == []


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_admin_reaches_member_management(
    container: FakeContainer, method: str, path: str, body: Any
) -> None:
    call(StaffRole.ADMIN, method, path, body)
    assert len(container.auth_service.calls) == 1
