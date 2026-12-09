from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import uuid

from fastapi import HTTPException
import pytest

from app.worker.upload_reconciler import main as worker


@pytest.fixture
def reconcile(monkeypatch):
    @asynccontextmanager
    async def begin():
        yield object()

    photos = []

    async def stale_photos(**kwargs):
        for photo in photos:
            yield photo

    querier = SimpleNamespace(
        list_stale_pending_transfer_photos=stale_photos,
        confirm_upload_request_photo_transfer=AsyncMock(return_value=object()),
        fail_upload_request_photo_transfer=AsyncMock(return_value=object()),
    )
    snapshot = SimpleNamespace(
        storage_key="staging/validated/unique.jpg",
        content_type="image/jpeg",
        file_name="photo.jpg",
        size_bytes=1234,
    )
    storage = SimpleNamespace(
        validate_and_freeze_direct_upload=AsyncMock(return_value=snapshot),
        delete_storage_key=AsyncMock(),
    )
    logger = Mock()
    monkeypatch.setattr(worker, "engine", SimpleNamespace(begin=begin))
    monkeypatch.setattr(
        worker.upload_request_photo_queries, "AsyncQuerier", lambda conn: querier
    )
    monkeypatch.setattr(worker, "storage_service", storage)
    monkeypatch.setattr(worker, "logger", logger)
    return SimpleNamespace(
        photos=photos,
        querier=querier,
        snapshot=snapshot,
        storage=storage,
        logger=logger,
    )


def _photo():
    return SimpleNamespace(
        id=uuid.uuid4(),
        staging_storage_key=f"staging/raw/{uuid.uuid4()}.jpg",
        file_name="photo.jpg",
    )


async def test_reconciler_persists_validated_snapshot_instead_of_raw_key(reconcile):
    photo = _photo()
    reconcile.photos.append(photo)

    await worker.run_reconcile_pass()

    reconcile.storage.validate_and_freeze_direct_upload.assert_awaited_once_with(
        staging_storage_key=photo.staging_storage_key, file_name=photo.file_name
    )
    reconcile.querier.confirm_upload_request_photo_transfer.assert_awaited_once_with(
        id=photo.id,
        size_bytes=reconcile.snapshot.size_bytes,
        mime_type=reconcile.snapshot.content_type,
        staging_storage_key=reconcile.snapshot.storage_key,
    )
    reconcile.storage.delete_storage_key.assert_not_awaited()
    reconcile.querier.fail_upload_request_photo_transfer.assert_not_awaited()
    assert reconcile.logger.info.call_args.args[1:] == (1, 1, 0)


@pytest.mark.parametrize("detail", ["Unsupported format", "File not found"])
async def test_reconciler_marks_invalid_upload_failed_and_continues(reconcile, detail):
    invalid, valid = _photo(), _photo()
    reconcile.photos.extend([invalid, valid])
    reconcile.storage.validate_and_freeze_direct_upload.side_effect = [
        HTTPException(status_code=400, detail=detail),
        reconcile.snapshot,
    ]

    await worker.run_reconcile_pass()

    reconcile.querier.fail_upload_request_photo_transfer.assert_awaited_once_with(
        id=invalid.id
    )
    assert (
        reconcile.querier.confirm_upload_request_photo_transfer.call_args.kwargs["id"]
        == valid.id
    )
    assert reconcile.logger.info.call_args.args[1:] == (2, 1, 1)


@pytest.mark.parametrize(
    "error", [RuntimeError("Storage unavailable"), HTTPException(status_code=500)]
)
async def test_reconciler_does_not_fail_upload_on_transient_storage_error(
    reconcile, error
):
    reconcile.photos.append(_photo())
    reconcile.storage.validate_and_freeze_direct_upload.side_effect = error

    with pytest.raises(type(error)):
        await worker.run_reconcile_pass()

    reconcile.querier.fail_upload_request_photo_transfer.assert_not_awaited()
    reconcile.querier.confirm_upload_request_photo_transfer.assert_not_awaited()
    reconcile.storage.delete_storage_key.assert_not_awaited()


async def test_reconciler_removes_own_snapshot_when_confirmation_loses_race(reconcile):
    reconcile.photos.append(_photo())
    reconcile.querier.confirm_upload_request_photo_transfer.return_value = None

    await worker.run_reconcile_pass()

    reconcile.storage.delete_storage_key.assert_awaited_once_with(
        reconcile.snapshot.storage_key
    )
    reconcile.querier.fail_upload_request_photo_transfer.assert_not_awaited()
    assert reconcile.logger.info.call_args.args[1:] == (1, 0, 0)


async def test_reconciler_removes_snapshot_and_propagates_database_error(reconcile):
    reconcile.photos.append(_photo())
    reconcile.querier.confirm_upload_request_photo_transfer.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        await worker.run_reconcile_pass()

    reconcile.storage.delete_storage_key.assert_awaited_once_with(
        reconcile.snapshot.storage_key
    )


async def test_reconciler_cleanup_failure_does_not_hide_database_error(reconcile):
    reconcile.photos.append(_photo())
    reconcile.querier.confirm_upload_request_photo_transfer.side_effect = RuntimeError(
        "Database unavailable"
    )
    reconcile.storage.delete_storage_key.side_effect = RuntimeError(
        "Storage unavailable"
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        await worker.run_reconcile_pass()

    reconcile.logger.exception.assert_called_once()


async def test_reconciler_does_not_count_failed_update_that_loses_race(reconcile):
    reconcile.photos.append(_photo())
    reconcile.storage.validate_and_freeze_direct_upload.side_effect = HTTPException(
        status_code=400, detail="Unsupported format"
    )
    reconcile.querier.fail_upload_request_photo_transfer.return_value = None

    await worker.run_reconcile_pass()

    assert reconcile.logger.info.call_args.args[1:] == (1, 0, 0)


async def test_reconciler_skips_empty_pass(reconcile):
    await worker.run_reconcile_pass()

    reconcile.storage.validate_and_freeze_direct_upload.assert_not_awaited()
    reconcile.logger.info.assert_not_called()
