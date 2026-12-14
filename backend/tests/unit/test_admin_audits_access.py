"""The member audit log under /admin/audits is for admins only."""

import datetime
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.container import get_container
from app.deps.cookie_auth import get_current_staff_user
from app.main import app
from db.generated.models import StaffRole, StaffUser


class RecordingAuditService:
    """Counts the calls that get past authorization."""

    def __init__(self) -> None:
        self.calls = 0

    async def list_audit_events(self, **kwargs: Any) -> list[Any]:
        self.calls += 1
        return []


class FakeContainer:
    def __init__(self) -> None:
        self.redis = object()
        self.audit_service = RecordingAuditService()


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


def list_audits(role: StaffRole | None) -> Response:
    if role is not None:
        app.dependency_overrides[get_current_staff_user] = lambda: staff(role)
    client = TestClient(app, raise_server_exceptions=False)
    return client.get("/admin/audits", params={"user_id": str(uuid.uuid4())})


@pytest.mark.parametrize("role", [StaffRole.MULTI, StaffRole.MULTI_TEAM_LEAD])
def test_non_admin_staff_cannot_list_audits(
    container: FakeContainer, role: StaffRole
) -> None:
    response = list_audits(role)

    assert response.status_code == 403
    assert response.json() == {"detail": "Admin access required"}
    assert container.audit_service.calls == 0


def test_admin_lists_audits(container: FakeContainer) -> None:
    response = list_audits(StaffRole.ADMIN)

    assert response.status_code == 200
    assert response.json() == {"items": []}
    assert container.audit_service.calls == 1


def test_signed_out_request_cannot_list_audits(container: FakeContainer) -> None:
    response = list_audits(None)

    assert response.status_code == 401
    assert container.audit_service.calls == 0
