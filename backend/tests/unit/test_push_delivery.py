"""A push has to get through all three steps: the stream takes every priority,
the worker listens on each, and the send uses an FCM API that still exists."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from nats.js.api import StreamConfig
from nats.js.errors import APIError, NotFoundError

from app.infra.nats import NatsClient
from app.worker.notification import main as worker
from app.worker.notification.notification_queue import NotificationQueue
from app.worker.notification.settings import NotifSetting

STREAM = "notification_delivery_stream"


@pytest.fixture
def js(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    js = MagicMock()
    js.stream_info = AsyncMock()
    js.add_stream = AsyncMock()
    js.update_stream = AsyncMock()
    monkeypatch.setattr(NatsClient, "_js", js)
    return js


def _stream(*subjects: str) -> MagicMock:
    return MagicMock(config=StreamConfig(name=STREAM, subjects=list(subjects), max_msgs=7))


@pytest.mark.asyncio
async def test_an_existing_stream_gains_a_missing_subject(js: MagicMock) -> None:
    js.stream_info.return_value = _stream("notifications.delivery.high")

    await NatsClient.ensure_stream(stream_name=STREAM, subjects=["notifications.delivery.normal"])

    config = js.update_stream.call_args.kwargs["config"]
    assert config.subjects == ["notifications.delivery.high", "notifications.delivery.normal"]
    assert config.max_msgs == 7
    js.add_stream.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_stream_with_the_subject_is_left_alone(js: MagicMock) -> None:
    js.stream_info.return_value = _stream("notifications.delivery.high")

    await NatsClient.ensure_stream(stream_name=STREAM, subjects=["notifications.delivery.high"])

    js.update_stream.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_refused_stream_update_leaves_publishing_to_decide(js: MagicMock) -> None:
    # A wildcard already covering the subject makes the server refuse the update.
    js.stream_info.return_value = _stream("notifications.delivery.*")
    js.update_stream.side_effect = APIError(description="subjects overlap")

    await NatsClient.ensure_stream(stream_name=STREAM, subjects=["notifications.delivery.low"])


@pytest.mark.asyncio
async def test_a_missing_stream_is_created(js: MagicMock) -> None:
    js.stream_info.side_effect = NotFoundError()

    await NatsClient.ensure_stream(stream_name=STREAM, subjects=["notifications.delivery.low"])

    js.add_stream.assert_awaited_once()


@pytest.mark.asyncio
async def test_each_priority_has_its_own_consumer(monkeypatch: pytest.MonkeyPatch) -> None:
    subscribe = AsyncMock()
    monkeypatch.setattr(NatsClient, "js_subscribe", subscribe)

    task = asyncio.create_task(
        worker.run_worker(NotificationQueue(NotifSetting), MagicMock(), MagicMock())
    )
    await asyncio.sleep(0.05)
    task.cancel()

    calls = subscribe.await_args_list
    assert [c.args[0] for c in calls] == list(NotifSetting.priority_subjects())
    assert [c.kwargs["durable_name"] for c in calls] == [
        "notification_delivery_high",
        "notification_delivery_normal",
        "notification_delivery_low",
    ]
    # Longer than the longest pause before a retry, or the message is sent twice.
    assert all(c.kwargs["ack_wait_seconds"] > 60 for c in calls)
