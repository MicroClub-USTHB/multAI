"""Stored photos are served inline only as photos, and never as a page."""

import datetime
import uuid
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.container import get_container
from app.core.stored_photo_response import stored_photo_response
from app.deps.cookie_auth import get_current_staff_user
from app.infra.minio import ObjectStream
from app.main import app
from db.generated.models import StaffRole, StaffUser
from tests.asgi_body import stream_of


@pytest.mark.parametrize(
    "content_type", ["image/jpeg", "image/png", "image/webp", "IMAGE/HEIC"]
)
def test_photos_are_served_inline(content_type: str) -> None:
    response = stored_photo_response(stream_of(b"bytes", "photo.jpg", content_type))

    assert response.media_type == content_type.lower()
    assert response.headers["content-disposition"] == 'inline; filename="photo.jpg"'
    assert response.headers["content-security-policy"] == "sandbox"
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    "content_type", ["text/html", "image/svg+xml", "application/xhtml+xml", "", None]
)
def test_anything_else_is_a_download(content_type: str | None) -> None:
    response = stored_photo_response(
        stream_of(b"<script>", "page.html", content_type)  # type: ignore[arg-type]
    )

    assert response.media_type == "application/octet-stream"
    assert response.headers["content-disposition"] == 'attachment; filename="page.html"'
    assert response.headers["content-security-policy"] == "sandbox"


def test_route_headers_are_kept_but_cannot_loosen_it() -> None:
    response = stored_photo_response(
        stream_of(b"bytes", "photo.jpg", "text/html"),
        headers={"Cache-Control": "private, no-cache", "Content-Disposition": "inline"},
    )

    assert response.headers["cache-control"] == "private, no-cache"
    assert response.headers["content-disposition"] == 'attachment; filename="photo.jpg"'


@pytest.fixture
def staff_client() -> Iterator[TestClient]:
    now = datetime.datetime.now(datetime.UTC)
    staff = StaffUser(
        id=uuid.uuid4(),
        email="staff@example.com",
        role=StaffRole.ADMIN.value,
        created_at=now,
        updated_at=now,
        password="",
    )

    class UploadRequests:
        async def get_request_photo_preview(self, **_: object) -> ObjectStream:
            return stream_of(b"<script>alert(1)</script>", "photo.html", "text/html")

    app.dependency_overrides[get_current_staff_user] = lambda: staff
    app.dependency_overrides[get_container] = lambda: SimpleNamespace(
        upload_requests_service=UploadRequests()
    )
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_upload_preview_never_renders_an_html_upload(staff_client: TestClient) -> None:
    response = staff_client.get(
        f"/staff/uploads/{uuid.uuid4()}/photos/{uuid.uuid4()}/preview"
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["content-security-policy"] == "sandbox"
