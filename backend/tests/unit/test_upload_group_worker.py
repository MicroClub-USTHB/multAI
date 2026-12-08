import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.worker.upload_group_worker.main import _handle_message
from app.worker.upload_group_worker.schema.event import UploadGroupImportRequestedEvent


@pytest.mark.asyncio
async def test_photo_events_go_out_only_after_the_approval_commits() -> None:
    order: list[str] = []
    conn = MagicMock()
    conn.commit = AsyncMock(side_effect=lambda: order.append("commit"))

    service = MagicMock()
    service.process_group_import = AsyncMock(
        return_value=MagicMock(requests=[MagicMock()])
    )
    service.defer_events = MagicMock(side_effect=lambda: order.append("defer"))
    service.approve_group = AsyncMock(side_effect=lambda **_: order.append("approve"))
    service.publish_deferred_events = AsyncMock(
        side_effect=lambda: order.append("publish")
    )
    container = MagicMock(upload_requests_service=service)
    container.staff_user_querier.get_staff_user_by_id = AsyncMock(
        return_value=MagicMock()
    )

    @asynccontextmanager
    async def connect():
        yield conn

    event = UploadGroupImportRequestedEvent(
        group_id=uuid.uuid4(),
        event_id=uuid.uuid4(),
        folder_id="folder",
        requested_by=uuid.uuid4(),
        visibility="private",
        auto_approve=True,
    )
    with (
        patch("app.worker.upload_group_worker.main.engine", MagicMock(connect=connect)),
        patch("app.worker.upload_group_worker.main.Container", return_value=container),
    ):
        await _handle_message(event.model_dump_json().encode())

    # commit after the import, then: hold, approve, commit, and only then send.
    assert order == ["commit", "defer", "approve", "commit", "publish"]
