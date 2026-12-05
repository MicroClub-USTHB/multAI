import asyncio
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.infra.google_drive import GoogleDriveFileDownload, GoogleDriveFileMetadata
from app.schema.internal.uploads import UploadPhotoInput
from app.service.staged_upload_storage import StoredObject
from app.service.upload_requests import UploadRequestsService
from db.generated.models import UploadRequestGroup, UploadRequestPhoto


def _service(storage: AsyncMock) -> UploadRequestsService:
    return UploadRequestsService(
        upload_request_group_querier=AsyncMock(),
        upload_request_querier=AsyncMock(),
        upload_request_photo_querier=AsyncMock(),
        photo_querier=AsyncMock(),
        staged_upload_storage=storage,
        staff_drive_service=AsyncMock(),
        staff_notifications_service=AsyncMock(),
    )


def _storage() -> AsyncMock:
    storage = AsyncMock()

    async def store(**kwargs):
        return StoredObject(
            storage_key=f"staging/{kwargs['file_name']}",
            content_type="image/jpeg",
            file_name=kwargs["file_name"],
        )

    storage.store_staging_object.side_effect = store
    return storage


def _inputs(count: int) -> list[UploadPhotoInput]:
    return [
        UploadPhotoInput(
            drive_file_id=f"f{i}", taken_at=None, day_number=None, visibility="public"
        )
        for i in range(count)
    ]


def _metadata(file_id: str) -> GoogleDriveFileMetadata:
    return GoogleDriveFileMetadata(
        id=file_id, name=f"{file_id}.jpg", mime_type="image/jpeg", size_bytes=10
    )


@pytest.mark.asyncio
async def test_downloads_overlap_up_to_the_limit_and_keep_input_order(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.DRIVE_IMPORT_CONCURRENCY", 3)
    running = 0
    peak = 0
    seen_metadata: list[GoogleDriveFileMetadata | None] = []

    async def fake_download(*, access_token, file_id, metadata=None):
        nonlocal running, peak
        seen_metadata.append(metadata)
        running += 1
        peak = max(peak, running)
        # Later files finish first, so order can only come from the code.
        await asyncio.sleep(0.01 * (10 - int(file_id[1:])))
        running -= 1
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    service = _service(_storage())
    inputs = _inputs(10)
    with patch(
        "app.service.upload_requests.GoogleDriveClient.download_file",
        side_effect=fake_download,
    ):
        staged = await service._download_and_stage_photos(
            upload_request_id=uuid.uuid4(),
            photos=inputs,
            access_token="tok",
            metadata_by_file_id={
                p.drive_file_id: _metadata(p.drive_file_id) for p in inputs
            },
        )

    assert peak == 3
    assert [s.photo.drive_file_id for s in staged] == [f"f{i}" for i in range(10)]
    assert all(m is not None for m in seen_metadata)


@pytest.mark.asyncio
async def test_a_failed_download_removes_what_was_already_stored(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.DRIVE_IMPORT_CONCURRENCY", 4)

    async def fake_download(*, access_token, file_id, metadata=None):
        if file_id == "f2":
            raise RuntimeError("drive down")
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    storage = _storage()
    service = _service(storage)
    with (
        patch(
            "app.service.upload_requests.GoogleDriveClient.download_file",
            side_effect=fake_download,
        ),
        pytest.raises(RuntimeError, match="drive down"),
    ):
        await service._download_and_stage_photos(
            upload_request_id=uuid.uuid4(),
            photos=_inputs(5),
            access_token="tok",
            metadata_by_file_id={},
        )

    deleted = sorted(c.args[0] for c in storage.delete_storage_key.call_args_list)
    assert deleted == [
        "staging/f0.jpg",
        "staging/f1.jpg",
        "staging/f3.jpg",
        "staging/f4.jpg",
    ]


def _group(group_id: uuid.UUID, status: str) -> UploadRequestGroup:
    return UploadRequestGroup(
        id=group_id,
        event_id=uuid.uuid4(),
        folder_id="folder",
        requested_by=uuid.uuid4(),
        total_photo_count=0,
        batch_count=0,
        processed_photo_count=0,
        failed_photo_count=0,
        processing_status=status,
        error_message=None,
        created_at=datetime.now(timezone.utc),
        status="pending",
        approved_by=None,
        approved_at=None,
        rejection_reason=None,
        source="drive",
    )


def _saved_photo(request_id: uuid.UUID, file_id: str) -> UploadRequestPhoto:
    return UploadRequestPhoto(
        id=uuid.uuid4(),
        upload_request_id=request_id,
        drive_file_id=file_id,
        file_name=f"{file_id}.jpg",
        mime_type="image/jpeg",
        size_bytes=10,
        staging_storage_key=f"staging/{file_id}.jpg",
        final_storage_key=None,
        taken_at=None,
        day_number=None,
        visibility="public",
        status="staged",
        created_at=datetime.now(timezone.utc),
        source="drive",
        transfer_status="uploaded",
    )


@pytest.mark.asyncio
async def test_import_resumes_after_the_saved_batches_and_commits_each_batch():
    group_id = uuid.uuid4()
    saved_request = MagicMock(id=uuid.uuid4())
    service = _service(_storage())
    groups = service.upload_request_group_querier
    groups.start_upload_request_group_processing.return_value = _group(
        group_id, "running"
    )
    groups.complete_upload_request_group_processing.return_value = _group(
        group_id, "completed"
    )
    service.staff_drive_service.staff_user_querier.get_staff_user_by_id.return_value = (
        MagicMock(id=uuid.uuid4())
    )
    service.staff_drive_service.get_access_token_for_staff_user.return_value = "tok"

    async def saved_requests(**kwargs):
        yield saved_request

    async def saved_photos(**kwargs):
        for i in range(20):  # the first batch made it before the restart
            yield _saved_photo(saved_request.id, f"f{i}")

    service.upload_request_querier.list_upload_requests_by_group_id = saved_requests
    service.upload_request_photo_querier.list_upload_request_photos_by_upload_request_ids = saved_photos
    service.upload_request_querier.create_upload_request.return_value = MagicMock(
        id=uuid.uuid4(), event_id=uuid.uuid4(), photo_count=20
    )
    service.upload_request_photo_querier.create_upload_request_photo.return_value = (
        _saved_photo(uuid.uuid4(), "new")
    )

    downloaded: list[str] = []

    async def fake_download(*, access_token, file_id, metadata=None):
        downloaded.append(file_id)
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    checkpoint = AsyncMock()
    with (
        patch(
            "app.service.upload_requests.GoogleDriveClient.list_folder_files",
            return_value=[_metadata(f"f{i}") for i in range(45)],
        ),
        patch(
            "app.service.upload_requests.GoogleDriveClient.download_file",
            side_effect=fake_download,
        ),
        patch("app.service.upload_requests.NatsClient.js_publish", new=AsyncMock()),
    ):
        details = await service.process_group_import(
            group_id=group_id,
            visibility="public",
            day_number=None,
            checkpoint=checkpoint,
        )

    assert details is not None
    assert sorted(downloaded) == sorted(f"f{i}" for i in range(20, 45))
    assert len(details.requests) == 3  # the saved one plus two new batches
    # started, progress set, then once per new batch
    assert checkpoint.await_count == 4
    progress = groups.update_upload_request_group_import_progress.call_args_list
    assert [c.args[0].processed_photo_count for c in progress] == [20, 40, 45]
    assert all(c.args[0].batch_count == 3 for c in progress)
