import asyncio
import urllib.error
import uuid
from datetime import datetime, timezone
from email.message import Message
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.exceptions import AppException
from app.infra.google_drive import (
    DriveFileTooLarge,
    GoogleDriveFileDownload,
    GoogleDriveFileMetadata,
)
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
        import_options=None,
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


def _drive_error(code: int, body: str) -> Exception:
    """The error the Drive client raises for one download: a 400 for the caller,
    caused by Google's HTTP error."""
    exc = AppException.bad_request(f"Google file download failed: {body}")
    exc.__cause__ = urllib.error.HTTPError("https://drive", code, body, Message(), None)
    return exc


@pytest.mark.asyncio
async def test_a_file_gone_from_drive_is_skipped_and_the_others_kept(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.DRIVE_IMPORT_CONCURRENCY", 4)

    async def fake_download(*, access_token, file_id, metadata=None):
        if file_id == "f2":
            raise _drive_error(404, '{"error": {"message": "File not found: f2."}}')
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    storage = _storage()
    service = _service(storage)
    inputs = _inputs(5)
    skipped: list = []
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
            skipped_out=skipped,
        )

    assert [s.photo.drive_file_id for s in staged] == ["f0", "f1", "f3", "f4"]
    assert [(s.drive_file_id, s.file_name) for s in skipped] == [("f2", "f2.jpg")]
    assert "not found on Google Drive" in skipped[0].reason
    storage.delete_storage_key.assert_not_called()


@pytest.mark.asyncio
async def test_a_file_over_the_size_limit_is_skipped():
    async def fake_download(*, access_token, file_id, metadata=None):
        if file_id == "f1":
            raise DriveFileTooLarge()
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    service = _service(_storage())
    skipped: list = []
    with patch(
        "app.service.upload_requests.GoogleDriveClient.download_file",
        side_effect=fake_download,
    ):
        staged = await service._download_and_stage_photos(
            upload_request_id=uuid.uuid4(),
            photos=_inputs(3),
            access_token="tok",
            metadata_by_file_id={},
            skipped_out=skipped,
        )

    assert [s.photo.drive_file_id for s in staged] == ["f0", "f2"]
    assert [(s.drive_file_id, s.reason) for s in skipped] == [
        ("f1", "Google Drive image exceeds maximum allowed size")
    ]


@pytest.mark.asyncio
async def test_a_file_that_is_not_an_image_is_skipped(monkeypatch):
    async def fake_download(*, access_token, file_id, metadata=None):
        meta = _metadata(file_id)
        if file_id == "f1":
            meta = GoogleDriveFileMetadata(
                id=file_id, name="notes.pdf", mime_type="application/pdf", size_bytes=10
            )
        return GoogleDriveFileDownload(metadata=meta, content=b"x")

    service = _service(_storage())
    skipped: list = []
    with patch(
        "app.service.upload_requests.GoogleDriveClient.download_file",
        side_effect=fake_download,
    ):
        staged = await service._download_and_stage_photos(
            upload_request_id=uuid.uuid4(),
            photos=_inputs(3),
            access_token="tok",
            metadata_by_file_id={},
            skipped_out=skipped,
        )

    assert [s.photo.drive_file_id for s in staged] == ["f0", "f2"]
    assert [s.drive_file_id for s in skipped] == ["f1"]
    assert "Unsupported image format" in skipped[0].reason


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        _drive_error(403, '{"error": {"errors": [{"reason": "rateLimitExceeded"}]}}'),
        _drive_error(400, '{"error": {"message": "API key not valid."}}'),
        RuntimeError("storage down"),
    ],
    ids=["throttled", "bad-key", "storage-down"],
)
async def test_an_error_that_is_not_about_the_file_still_stops_the_batch(error):
    async def fake_download(*, access_token, file_id, metadata=None):
        if file_id == "f1":
            raise error
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    storage = _storage()
    service = _service(storage)
    skipped: list = []
    with (
        patch(
            "app.service.upload_requests.GoogleDriveClient.download_file",
            side_effect=fake_download,
        ),
        pytest.raises(type(error)),
    ):
        await service._download_and_stage_photos(
            upload_request_id=uuid.uuid4(),
            photos=_inputs(3),
            access_token="tok",
            metadata_by_file_id={},
            skipped_out=skipped,
        )

    assert skipped == []
    deleted = sorted(c.args[0] for c in storage.delete_storage_key.call_args_list)
    assert deleted == ["staging/f0.jpg", "staging/f2.jpg"]


@pytest.mark.asyncio
async def test_without_skipping_a_missing_file_fails_with_the_same_error_as_before():
    async def fake_download(*, access_token, file_id, metadata=None):
        raise _drive_error(404, "File not found")

    service = _service(_storage())
    with (
        patch(
            "app.service.upload_requests.GoogleDriveClient.download_file",
            side_effect=fake_download,
        ),
        pytest.raises(HTTPException) as raised,
    ):
        await service._download_and_stage_photos(
            upload_request_id=uuid.uuid4(),
            photos=_inputs(1),
            access_token="tok",
            metadata_by_file_id={},
        )

    assert raised.value.status_code == 400
    assert raised.value.detail == "Google file download failed: File not found"


def _import_service() -> UploadRequestsService:
    """A service set up for a folder import with nothing saved yet."""
    service = _service(_storage())
    groups = service.upload_request_group_querier
    group_id = uuid.uuid4()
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

    async def nothing_saved(**kwargs):
        return
        yield

    service.upload_request_querier.list_upload_requests_by_group_id = nothing_saved
    service.upload_request_photo_querier.list_upload_request_photos_by_upload_request_ids = nothing_saved

    async def new_request(params):
        return MagicMock(
            id=uuid.uuid4(), event_id=uuid.uuid4(), photo_count=params.photo_count
        )

    async def resized_request(*, id, photo_count):
        return MagicMock(id=id, event_id=uuid.uuid4(), photo_count=photo_count)

    async def new_photo(params):
        return _saved_photo(params.upload_request_id, params.drive_file_id)

    service.upload_request_querier.create_upload_request.side_effect = new_request
    service.upload_request_querier.set_upload_request_photo_count.side_effect = (
        resized_request
    )
    service.upload_request_photo_querier.create_upload_request_photo.side_effect = (
        new_photo
    )
    return service


async def _run_import(service: UploadRequestsService, fake_download, file_count: int):
    with (
        patch(
            "app.service.upload_requests.GoogleDriveClient.list_folder_files",
            # zero-padded so the name order the import uses is the numeric order
            return_value=[_metadata(f"p{i:02d}") for i in range(file_count)],
        ),
        patch(
            "app.service.upload_requests.GoogleDriveClient.download_file",
            side_effect=fake_download,
        ),
        patch("app.service.upload_requests.NatsClient.js_publish", new=AsyncMock()),
    ):
        return await service.process_group_import(
            group_id=uuid.uuid4(),
            visibility="private",
            day_number=None,
            checkpoint=AsyncMock(),
        )


@pytest.mark.asyncio
async def test_import_skips_a_file_deleted_from_drive_and_finishes():
    service = _import_service()

    async def fake_download(*, access_token, file_id, metadata=None):
        if file_id == "p05":
            raise _drive_error(404, "File not found: p05.")
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    details = await _run_import(service, fake_download, file_count=45)

    assert details is not None
    assert sum(len(r.photos) for r in details.requests) == 44
    # the batch that lost a file counts only the 19 it kept
    service.upload_request_querier.set_upload_request_photo_count.assert_awaited_once()
    assert (
        service.upload_request_querier.set_upload_request_photo_count.call_args.kwargs[
            "photo_count"
        ]
        == 19
    )
    done = service.upload_request_group_querier.complete_upload_request_group_processing.call_args.args[
        0
    ]
    assert (
        done.total_photo_count,
        done.processed_photo_count,
        done.failed_photo_count,
    ) == (45, 44, 1)
    assert done.batch_count == 3
    assert done.error_message.startswith(
        "1 file(s) could not be imported: p05.jpg: not found"
    )
    service.upload_request_group_querier.fail_upload_request_group_processing.assert_not_called()


@pytest.mark.asyncio
async def test_import_that_stops_keeps_the_batches_already_saved():
    service = _import_service()

    async def fake_download(*, access_token, file_id, metadata=None):
        if file_id == "p25":
            raise RuntimeError("storage down")
        return GoogleDriveFileDownload(metadata=_metadata(file_id), content=b"x")

    details = await _run_import(service, fake_download, file_count=45)

    assert details is None
    failed = service.upload_request_group_querier.fail_upload_request_group_processing.call_args.args[
        0
    ]
    assert (
        failed.processed_photo_count,
        failed.failed_photo_count,
        failed.batch_count,
    ) == (20, 25, 1)
    assert failed.error_message.startswith(
        "Stopped after 20 of 45 photos, which are kept"
    )
    assert "storage down" in failed.error_message
    # only the batch that failed is removed: its request, and its own staged files
    assert service.upload_request_querier.delete_upload_request.await_count == 1
    deleted = {
        c.args[0]
        for c in service.staged_upload_storage.delete_storage_key.call_args_list
    }
    assert not deleted & {f"staging/p{i:02d}.jpg" for i in range(20)}


@pytest.mark.asyncio
async def test_import_where_no_file_can_be_downloaded_fails_and_says_why():
    service = _import_service()

    async def fake_download(*, access_token, file_id, metadata=None):
        raise _drive_error(403, "The user does not have sufficient permissions")

    details = await _run_import(service, fake_download, file_count=3)

    assert details is None
    failed = service.upload_request_group_querier.fail_upload_request_group_processing.call_args.args[
        0
    ]
    assert (failed.processed_photo_count, failed.failed_photo_count) == (0, 3)
    assert failed.error_message.startswith("3 file(s) could not be imported")
    service.upload_request_group_querier.complete_upload_request_group_processing.assert_not_called()


def _stopped_group_details(processing_status: str):
    group = _group(uuid.uuid4(), processing_status)
    request = MagicMock(id=uuid.uuid4(), status="pending", requested_by=uuid.uuid4())
    photos = [_saved_photo(request.id, f"p{i:02d}") for i in range(2)]
    return group, request, photos


@pytest.mark.asyncio
async def test_a_stopped_import_can_be_rejected_which_removes_its_kept_files():
    service = _import_service()
    group, request, photos = _stopped_group_details("failed")
    service.get_group_details = AsyncMock(
        return_value=MagicMock(group=group, requests=[MagicMock(request=request)])
    )
    service._ensure_all_requests_are_pending = MagicMock()
    service._reject_request_without_side_effects = AsyncMock(
        return_value=(request, photos, photos)
    )
    service.upload_request_group_querier.reject_upload_request_group.return_value = (
        group
    )

    with patch("app.service.upload_requests.NatsClient.js_publish", new=AsyncMock()):
        await service.reject_group(
            group_id=group.id, approved_by=MagicMock(id=uuid.uuid4()), reason="stopped"
        )

    deleted = {
        c.args[0]
        for c in service.staged_upload_storage.delete_storage_key.call_args_list
    }
    assert deleted == {"staging/p00.jpg", "staging/p01.jpg"}


@pytest.mark.asyncio
async def test_a_running_import_still_cannot_be_rejected_and_a_stopped_one_not_approved():
    service = _import_service()
    running, _, _ = _stopped_group_details("running")
    service.get_group_details = AsyncMock(
        return_value=MagicMock(group=running, requests=[])
    )
    with pytest.raises(HTTPException, match="still running"):
        await service.reject_group(
            group_id=running.id, approved_by=MagicMock(id=uuid.uuid4()), reason=None
        )

    stopped, _, _ = _stopped_group_details("failed")
    service.get_group_details = AsyncMock(
        return_value=MagicMock(group=stopped, requests=[])
    )
    with pytest.raises(HTTPException, match="not completed"):
        await service.approve_group(
            group_id=stopped.id, approved_by=MagicMock(id=uuid.uuid4())
        )
