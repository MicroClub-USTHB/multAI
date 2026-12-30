"""Resuming a stopped Drive folder import from the staff app."""

import dataclasses
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.infra.nats import NatsSubjects
from app.schema.response.staff.upload_groups import (
    UploadRequestGroupSchema,
    UploadRequestGroupSummaryListResponse,
)
from app.service.upload_requests import UploadRequestGroupDetails, UploadRequestsService
from db.generated.models import UploadRequestGroup

OPTIONS = {
    "visibility": "private",
    "day_number": 2,
    "recursive": True,
    "auto_approve": True,
    "use_api_key": True,
}


def _service() -> UploadRequestsService:
    return UploadRequestsService(
        upload_request_group_querier=AsyncMock(),
        upload_request_querier=AsyncMock(),
        upload_request_photo_querier=AsyncMock(),
        photo_querier=AsyncMock(),
        staged_upload_storage=AsyncMock(),
        staff_drive_service=AsyncMock(),
        staff_notifications_service=AsyncMock(),
    )


def _group(**overrides) -> UploadRequestGroup:
    values = dict(
        id=uuid.uuid4(),
        event_id=uuid.uuid4(),
        folder_id="folder",
        requested_by=uuid.uuid4(),
        approved_by=None,
        status="pending",
        total_photo_count=45,
        batch_count=1,
        created_at=datetime.now(timezone.utc),
        approved_at=None,
        rejection_reason=None,
        processing_status="failed",
        processed_photo_count=20,
        failed_photo_count=25,
        error_message="Stopped after 20 of 45 photos, which are kept: storage down",
        source="drive",
        import_options=OPTIONS,
    )
    values.update(overrides)
    return UploadRequestGroup(**values)


def _admin():
    return MagicMock(id=uuid.uuid4(), role="admin")


async def _no_requests(**kwargs):
    return
    yield


def _published(mock_publish) -> dict:
    subject, data = mock_publish.call_args.args
    assert subject == NatsSubjects.STAFF_UPLOAD_GROUP_IMPORT_REQUESTED
    return json.loads(data)


@pytest.mark.asyncio
async def test_a_new_import_keeps_its_options_and_sends_them(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.GOOGLE_API_KEY", "key")
    service = _service()
    staff = _admin()
    group = _group(
        processing_status="pending", error_message=None, requested_by=staff.id
    )
    service.upload_request_group_querier.create_upload_request_group.return_value = (
        group
    )

    with patch(
        "app.service.upload_requests.NatsClient.js_publish", new=AsyncMock()
    ) as publish:
        await service.create_group_from_folder(
            event_id=group.event_id,
            folder_id="folder",
            visibility="private",
            day_number=2,
            requested_by=staff,
            recursive=True,
            auto_approve=True,
            use_api_key=True,
        )

    params = (
        service.upload_request_group_querier.create_upload_request_group.call_args.args[
            0
        ]
    )
    assert params.import_options == OPTIONS
    sent = _published(publish)
    assert {k: sent[k] for k in OPTIONS} == OPTIONS
    assert sent["requested_by"] == str(staff.id)


@pytest.mark.asyncio
async def test_resuming_a_stopped_import_sends_it_again_as_the_requester():
    service = _service()
    stopped = _group()
    queued = dataclasses.replace(
        stopped, processing_status="pending", error_message=None
    )
    groups = service.upload_request_group_querier
    # read once to check it, once more for the answer after it was queued
    groups.get_upload_request_group_by_id.side_effect = [stopped, queued]
    groups.queue_upload_request_group_resume.return_value = queued
    service.upload_request_querier.list_upload_requests_by_group_id = _no_requests

    with patch(
        "app.service.upload_requests.NatsClient.js_publish", new=AsyncMock()
    ) as publish:
        details = await service.resume_group_import(
            group_id=stopped.id, current_staff_user=_admin()
        )

    groups.queue_upload_request_group_resume.assert_awaited_once_with(id=stopped.id)
    sent = _published(publish)
    assert sent["group_id"] == str(stopped.id)
    assert sent["folder_id"] == "folder"
    # the original requester, so an import from someone's own Drive keeps their access
    assert sent["requested_by"] == str(stopped.requested_by)
    assert {k: sent[k] for k in OPTIONS} == OPTIONS
    assert details.group.processing_status == "pending"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "group",
    [
        _group(processing_status="running"),
        _group(processing_status="completed"),
        _group(status="rejected"),
        _group(source="direct", folder_id=None, import_options=None),
        _group(import_options=None),  # started before the options were kept
    ],
    ids=["running", "completed", "rejected", "direct-upload", "old-import"],
)
async def test_only_a_stopped_drive_import_with_its_options_can_be_resumed(group):
    service = _service()
    service.upload_request_group_querier.get_upload_request_group_by_id.return_value = (
        group
    )

    with pytest.raises(HTTPException) as raised:
        await service.resume_group_import(
            group_id=group.id, current_staff_user=_admin()
        )

    assert raised.value.status_code == 400
    service.upload_request_group_querier.queue_upload_request_group_resume.assert_not_called()


@pytest.mark.asyncio
async def test_a_second_click_on_resume_does_not_send_the_import_twice():
    service = _service()
    stopped = _group()
    groups = service.upload_request_group_querier
    groups.get_upload_request_group_by_id.return_value = stopped
    groups.queue_upload_request_group_resume.return_value = None  # the first click won

    with (
        patch(
            "app.service.upload_requests.NatsClient.js_publish", new=AsyncMock()
        ) as publish,
        pytest.raises(HTTPException) as raised,
    ):
        await service.resume_group_import(
            group_id=stopped.id, current_staff_user=_admin()
        )

    assert raised.value.status_code == 409
    publish.assert_not_called()


@pytest.mark.asyncio
async def test_a_resume_that_cannot_reach_the_queue_fails_so_the_import_stays_stopped():
    service = _service()
    stopped = _group()
    groups = service.upload_request_group_querier
    groups.get_upload_request_group_by_id.return_value = stopped
    groups.queue_upload_request_group_resume.return_value = dataclasses.replace(
        stopped, processing_status="pending", error_message=None
    )

    with (
        patch(
            "app.service.upload_requests.NatsClient.js_publish",
            new=AsyncMock(side_effect=ConnectionError("nats down")),
        ),
        pytest.raises(HTTPException) as raised,
    ):
        await service.resume_group_import(
            group_id=stopped.id, current_staff_user=_admin()
        )

    # The error rolls the request back, so the group is still failed and resumable.
    assert raised.value.status_code >= 500


@pytest.mark.asyncio
async def test_someone_else_cannot_resume_an_import_they_cannot_see():
    service = _service()
    stopped = _group()
    service.upload_request_group_querier.get_upload_request_group_by_id.return_value = (
        stopped
    )
    member = MagicMock(id=uuid.uuid4(), role="multi")

    with pytest.raises(HTTPException) as raised:
        await service.resume_group_import(
            group_id=stopped.id, current_staff_user=member
        )

    assert raised.value.status_code == 403


def test_the_staff_app_is_told_which_imports_can_be_resumed():
    stopped = _group()
    finished = _group(processing_status="completed", error_message=None)
    as_text = _group(import_options=json.dumps(OPTIONS))  # jsonb read without the codec

    detail = UploadRequestGroupSchema.from_details(
        UploadRequestGroupDetails(group=stopped, requests=[])
    )
    summaries = UploadRequestGroupSummaryListResponse.from_groups(
        [stopped, finished, as_text]
    )

    assert detail.can_resume is True
    assert [item.can_resume for item in summaries.items] == [True, False, True]
    assert "import_options" not in detail.model_dump()


@pytest.mark.parametrize(
    "role, status", [("multi", 403), ("multi_team_lead", 403), ("admin", 200)]
)
def test_only_an_admin_can_resume_an_import(role: str, status: int) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.container import get_container
    from app.deps.cookie_auth import get_current_staff_user
    from app.router.staff.drive import router

    stopped = _group()
    service = AsyncMock()
    service.resume_group_import.return_value = UploadRequestGroupDetails(
        group=dataclasses.replace(stopped, processing_status="pending"), requests=[]
    )
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_container] = lambda: MagicMock(
        upload_requests_service=service
    )
    app.dependency_overrides[get_current_staff_user] = lambda: MagicMock(
        id=uuid.uuid4(), role=role
    )

    res = TestClient(app).post(f"/drive/groups/{stopped.id}/resume")

    assert res.status_code == status
    if status == 200:
        assert res.json()["processing_status"] == "pending"
        service.resume_group_import.assert_awaited_once()
    else:
        service.resume_group_import.assert_not_called()
