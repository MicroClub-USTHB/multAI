from unittest.mock import AsyncMock, MagicMock

import pytest
from nats.js.api import ConsumerConfig
from nats.js.errors import NotFoundError

from app.infra.nats import NatsClient


@pytest.fixture
def js(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    js = MagicMock()
    js.consumer_info = AsyncMock()
    js.add_consumer = AsyncMock()
    monkeypatch.setattr(NatsClient, "_js", js)
    return js


async def _apply(**limits: float) -> ConsumerConfig | None:
    return await NatsClient._apply_consumer_limits(
        stream_name="photo_processing",
        durable_name="photo_processing_worker",
        max_ack_pending=limits.get("max_ack_pending"),
        ack_wait_seconds=limits.get("ack_wait"),
        max_deliver=limits.get("max_deliver"),  # type: ignore[arg-type]
    )


@pytest.mark.asyncio
async def test_an_existing_consumer_is_updated_in_place(js: MagicMock) -> None:
    current = ConsumerConfig(
        durable_name="photo_processing_worker",
        deliver_subject="_INBOX.abc",
        filter_subject="photo.process",
        ack_wait=30,
        max_ack_pending=1000,
    )
    js.consumer_info.return_value = MagicMock(config=current)

    assert await _apply(max_ack_pending=4, ack_wait=300) is None

    js.add_consumer.assert_awaited_once()
    (stream,) = js.add_consumer.call_args.args
    updated = js.add_consumer.call_args.kwargs["config"]
    assert stream == "photo_processing"
    assert (updated.max_ack_pending, updated.ack_wait) == (4, 300)
    # Everything else is kept, so the bound subscription keeps its inbox.
    assert updated.deliver_subject == "_INBOX.abc"
    assert updated.filter_subject == "photo.process"


@pytest.mark.asyncio
async def test_a_consumer_already_at_the_limits_is_left_alone(js: MagicMock) -> None:
    js.consumer_info.return_value = MagicMock(
        config=ConsumerConfig(ack_wait=300, max_ack_pending=4)
    )

    assert await _apply(max_ack_pending=4, ack_wait=300) is None

    js.add_consumer.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_missing_consumer_gets_the_limits_at_creation(js: MagicMock) -> None:
    js.consumer_info.side_effect = NotFoundError()

    config = await _apply(max_ack_pending=4, ack_wait=300)

    assert config is not None
    assert (config.max_ack_pending, config.ack_wait) == (4, 300)
    js.add_consumer.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_delivery_cap_is_set_on_a_live_consumer(js: MagicMock) -> None:
    # A photo that kills the worker raises nothing; only the server can stop
    # redelivering it.
    js.consumer_info.return_value = MagicMock(
        config=ConsumerConfig(ack_wait=300, max_ack_pending=4, max_deliver=-1)
    )

    assert await _apply(max_ack_pending=2, ack_wait=300, max_deliver=12) is None

    updated = js.add_consumer.call_args.kwargs["config"]
    assert (updated.max_ack_pending, updated.max_deliver) == (2, 12)
