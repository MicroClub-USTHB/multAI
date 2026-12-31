"""What a request wrote is saved before the client hears it worked: its next
request may arrive at once (an upload's first batch, right after its group)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fastapi import Depends, FastAPI

import app.container
import app.infra.database

pytestmark = pytest.mark.asyncio


class FakeEngine:
    def __init__(self, events: list[str], commit_error: Exception | None = None) -> None:
        self.events = events
        self.commit_error = commit_error

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[object]:
        yield object()
        if self.commit_error:
            raise self.commit_error
        self.events.append("commit")


async def _post(monkeypatch: pytest.MonkeyPatch, engine: FakeEngine) -> int:
    monkeypatch.setattr(app.infra.database, "engine", engine)
    monkeypatch.setattr(app.container, "Container", lambda conn: conn)
    api = FastAPI()

    @api.post("/write")
    async def write(container: Any = Depends(app.container.get_container)) -> None:
        return None

    async def recording(scope: Any, receive: Any, send: Any) -> None:
        async def record(message: Any) -> None:
            if message["type"] == "http.response.start":
                engine.events.append("response")
            await send(message)

        await api(scope, receive, record)

    transport = httpx.ASGITransport(app=recording, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return (await client.post("/write")).status_code


async def test_commits_before_answering(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FakeEngine([])

    assert await _post(monkeypatch, engine) == 200
    assert engine.events == ["commit", "response"]


async def test_a_failed_commit_is_not_answered_as_success(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FakeEngine([], commit_error=RuntimeError("connection lost"))

    assert await _post(monkeypatch, engine) == 500
