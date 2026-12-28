import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from fastapi import HTTPException
from app.infra.nats import NatsSubjects
from app.service.photo_failures import PhotoFailuresService


def _entry(payload: object) -> MagicMock:
    entry = MagicMock()
    entry.id = uuid.uuid4()
    entry.photo_id = uuid.uuid4()
    entry.payload = payload
    return entry


@pytest.fixture
def dlq():
    return AsyncMock()


@pytest.fixture
def approval():
    return AsyncMock()


@pytest.fixture
def service(dlq, approval):
    return PhotoFailuresService(dlq_querier=dlq, photo_approval_service=approval)


@pytest.mark.asyncio
async def test_retry_resolves_then_republishes_the_original_message(service, dlq):
    payload = {"photo_id": str(uuid.uuid4()), "image_ref": "a.jpg", "check": 1}
    dlq.resolve_photo_dlq.return_value = _entry(payload)
    staff = uuid.uuid4()

    with patch("app.service.photo_failures.NatsClient.js_publish", new=AsyncMock()) as publish:
        await service.retry(uuid.uuid4(), staff_id=staff)

    assert dlq.resolve_photo_dlq.call_args.kwargs["status"] == "retried"
    assert dlq.resolve_photo_dlq.call_args.kwargs["resolved_by"] == staff
    subject, body = publish.call_args.args
    assert subject == NatsSubjects.PHOTO_PROCESS
    assert json.loads(body) == payload


@pytest.mark.asyncio
async def test_retry_publish_failure_raises_so_the_resolve_rolls_back(service, dlq):
    dlq.resolve_photo_dlq.return_value = _entry({"photo_id": "x"})

    with patch(
        "app.service.photo_failures.NatsClient.js_publish",
        new=AsyncMock(side_effect=ConnectionError("nats down")),
    ):
        with pytest.raises(ConnectionError):
            await service.retry(uuid.uuid4(), staff_id=uuid.uuid4())


@pytest.mark.asyncio
async def test_remove_deletes_the_photo(service, dlq, approval):
    entry = _entry({})
    dlq.resolve_photo_dlq.return_value = entry

    await service.remove(uuid.uuid4(), staff_id=uuid.uuid4())

    assert dlq.resolve_photo_dlq.call_args.kwargs["status"] == "removed"
    approval.remove_photo.assert_awaited_once_with(entry.photo_id)


@pytest.mark.asyncio
async def test_already_handled_is_a_conflict(service, dlq, approval):
    dlq.resolve_photo_dlq.return_value = None
    dlq.get_photo_dlq.return_value = _entry({})

    with pytest.raises(HTTPException) as err:
        await service.remove(uuid.uuid4(), staff_id=uuid.uuid4())

    assert err.value.status_code == 409
    approval.remove_photo.assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_failure_is_not_found(service, dlq):
    dlq.resolve_photo_dlq.return_value = None
    dlq.get_photo_dlq.return_value = None

    with pytest.raises(HTTPException) as err:
        await service.retry(uuid.uuid4(), staff_id=uuid.uuid4())

    assert err.value.status_code == 404
