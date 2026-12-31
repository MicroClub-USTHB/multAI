"""A push has to get through all three steps: the stream takes every priority,
the worker listens on each, and the send uses an FCM API that still exists."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from nats.js.api import StreamConfig
from nats.js.errors import APIError, NotFoundError

from app.infra.nats import NatsClient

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
