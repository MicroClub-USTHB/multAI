"""Who may list and decide the refused group photos."""

import uuid
from collections.abc import Iterator
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.container import get_container
from app.deps.cookie_auth import get_current_staff_user
from app.router.staff.photo_reviews import router

STAFF_ID = uuid.uuid4()


@pytest.fixture
def service() -> AsyncMock:
    svc = AsyncMock()
    svc.list_reviews.return_value = (0, [])
    svc.publish_reviewed.return_value = SimpleNamespace(
        id=uuid.uuid4(), photo_id=uuid.uuid4(), status="approved"
    )
    svc.remove_reviewed.return_value = SimpleNamespace(
        id=uuid.uuid4(), photo_id=uuid.uuid4(), status="rejected"
    )
    return svc


@pytest.fixture
def app(service: AsyncMock) -> Iterator[FastAPI]:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_container] = lambda: SimpleNamespace(
        photo_approval_service=service
    )
    yield app


def _as(app: FastAPI, role: str) -> TestClient:
    app.dependency_overrides[get_current_staff_user] = lambda: SimpleNamespace(
        id=STAFF_ID, role=role
    )
    return TestClient(app)


@pytest.mark.parametrize("role", ["multi", "multi_team_lead", "admin"])
def test_all_staff_see_the_requests(app: FastAPI, role: str) -> None:
    res = _as(app, role).get("/photo-reviews")
    assert res.status_code == 200
    assert res.json() == {"total": 0, "items": []}


@pytest.mark.parametrize(
    "action, method", [("publish", "publish_reviewed"), ("remove", "remove_reviewed")]
)
def test_only_leads_decide(
    app: FastAPI, service: AsyncMock, action: str, method: str
) -> None:
    review_id = uuid.uuid4()
    path = f"/photo-reviews/{review_id}/{action}"

    assert _as(app, "multi").post(path).status_code == 403
    getattr(service, method).assert_not_awaited()

    assert _as(app, "multi_team_lead").post(path).status_code == 200
    getattr(service, method).assert_awaited_once_with(review_id, staff_id=STAFF_ID)
