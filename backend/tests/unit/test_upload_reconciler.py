"""The reconciler confirms stale direct uploads without the browser, so it must
hold them to the same check as a confirm."""

import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infra.minio import ObjectStat
from app.worker.upload_reconciler import main as reconciler


@pytest.fixture
def querier(monkeypatch):
    querier = MagicMock()
    querier.confirm_upload_request_photo_transfer = AsyncMock()
    querier.fail_upload_request_photo_transfer = AsyncMock()

    @asynccontextmanager
    async def begin():
        yield object()

    monkeypatch.setattr(reconciler, "engine", SimpleNamespace(begin=begin))
    monkeypatch.setattr(
        reconciler.upload_request_photo_queries,
        "AsyncQuerier",
        lambda conn: querier,
    )
    return querier


@pytest.fixture
def storage(monkeypatch):
    storage = AsyncMock()
    monkeypatch.setattr(reconciler, "storage_service", storage)
    return storage


def _stale(querier) -> uuid.UUID:
    photo = SimpleNamespace(id=uuid.uuid4(), staging_storage_key="staging/r/p.jpg")

    async def stale_photos(dollar_1):
        yield photo

    querier.list_stale_pending_transfer_photos = stale_photos
    return photo.id


async def test_a_stale_upload_that_is_a_photo_is_confirmed(querier, storage):
    photo_id = _stale(querier)
    storage.stat_staging_object.return_value = ObjectStat(
        size=1000, content_type="image/png"
    )
    storage.photo_type.return_value = "image/jpeg"

    await reconciler.run_reconcile_pass()

    querier.confirm_upload_request_photo_transfer.assert_awaited_once_with(
        id=photo_id, size_bytes=1000, mime_type="image/jpeg"
    )
    querier.fail_upload_request_photo_transfer.assert_not_awaited()


async def test_a_stale_upload_that_is_not_a_photo_is_failed(querier, storage):
    photo_id = _stale(querier)
    storage.stat_staging_object.return_value = ObjectStat(
        size=1000, content_type="text/html"
    )
    storage.photo_type.return_value = None

    await reconciler.run_reconcile_pass()

    querier.confirm_upload_request_photo_transfer.assert_not_awaited()
    querier.fail_upload_request_photo_transfer.assert_awaited_once_with(id=photo_id)


async def test_a_stale_upload_over_the_size_limit_is_failed(querier, storage):
    photo_id = _stale(querier)
    storage.stat_staging_object.return_value = ObjectStat(
        size=20 * 1024 * 1024 + 1, content_type="image/jpeg"
    )
    storage.photo_type.return_value = "image/jpeg"

    await reconciler.run_reconcile_pass()

    querier.confirm_upload_request_photo_transfer.assert_not_awaited()
    querier.fail_upload_request_photo_transfer.assert_awaited_once_with(id=photo_id)


async def test_a_stale_upload_that_never_arrived_is_failed(querier, storage):
    photo_id = _stale(querier)
    storage.stat_staging_object.return_value = None

    await reconciler.run_reconcile_pass()

    storage.photo_type.assert_not_awaited()
    querier.fail_upload_request_photo_transfer.assert_awaited_once_with(id=photo_id)
