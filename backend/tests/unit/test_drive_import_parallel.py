import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest

from app.infra.google_drive import GoogleDriveFileDownload, GoogleDriveFileMetadata
from app.schema.internal.uploads import UploadPhotoInput
from app.service.staged_upload_storage import StoredObject
from app.service.upload_requests import UploadRequestsService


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
