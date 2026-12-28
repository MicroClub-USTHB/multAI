from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infra import nats as nats_module
from app.infra.nats import MAX_DELIVERIES, NatsClient, retry_delay_seconds


def _msg(delivered: int) -> MagicMock:
    msg = MagicMock()
    msg.data = b"{}"
    msg.metadata.num_delivered = delivered
    msg.ack = AsyncMock()
    msg.nak = AsyncMock()
    msg.term = AsyncMock()
    return msg


@pytest.fixture
def subscribed(monkeypatch: pytest.MonkeyPatch):
    """js_subscribe with a fake JetStream; returns the callback it registers."""
    js = MagicMock()
    js.subscribe = AsyncMock()
    monkeypatch.setattr(NatsClient, "_js", js)
    monkeypatch.setattr(NatsClient, "ensure_stream", AsyncMock())

    async def subscribe(callback):
        await NatsClient.js_subscribe(
            "photo.process", callback, stream_name="photo_processing"
        )
        return js.subscribe.call_args.kwargs["cb"]

    return subscribe


def test_the_retry_delay_grows_then_caps() -> None:
    assert [retry_delay_seconds(n) for n in range(1, 10)] == [
        5,
        10,
        20,
        40,
        80,
        160,
        300,
        300,
        300,
    ]


@pytest.mark.asyncio
async def test_a_handled_message_is_acked(subscribed) -> None:
    cb = await subscribed(AsyncMock())
    msg = _msg(delivered=1)

    await cb(msg)

    msg.ack.assert_awaited_once()
    msg.nak.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_failed_message_is_retried_later_not_at_once(subscribed) -> None:
    cb = await subscribed(AsyncMock(side_effect=RuntimeError("db down")))
    msg = _msg(delivered=3)

    await cb(msg)  # does not raise into the client

    msg.nak.assert_awaited_once_with(delay=20)
    msg.ack.assert_not_awaited()
    msg.term.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_message_failing_every_time_is_eventually_dropped(subscribed) -> None:
    cb = await subscribed(AsyncMock(side_effect=ValueError("bad enum")))
    msg = _msg(delivered=MAX_DELIVERIES)

    await cb(msg)

    msg.term.assert_awaited_once()
    msg.nak.assert_not_awaited()


def test_the_limits_allow_a_restart_to_pass() -> None:
    waited = sum(retry_delay_seconds(n) for n in range(1, nats_module.MAX_DELIVERIES))
    assert waited >= 15 * 60


@pytest.mark.asyncio
async def test_give_up_hook_runs_only_on_the_last_delivery() -> None:
    on_give_up = AsyncMock()
    error = ValueError("db down")

    early = _msg(delivered=1)
    await NatsClient._settle_failed_message(
        early, "photo.process", error, on_give_up=on_give_up
    )
    on_give_up.assert_not_awaited()

    last = _msg(delivered=MAX_DELIVERIES)
    await NatsClient._settle_failed_message(
        last, "photo.process", error, on_give_up=on_give_up
    )
    on_give_up.assert_awaited_once_with(last.data, error, MAX_DELIVERIES)
    last.term.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_failing_give_up_hook_still_terminates_the_message() -> None:
    on_give_up = AsyncMock(side_effect=RuntimeError("db still down"))
    msg = _msg(delivered=MAX_DELIVERIES)

    await NatsClient._settle_failed_message(
        msg, "photo.process", ValueError("x"), on_give_up=on_give_up
    )

    msg.term.assert_awaited_once()
