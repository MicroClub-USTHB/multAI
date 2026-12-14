"""Startup migration guard. No database needed."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.core import schema


def _script(revisions: list[str], *, fail: bool = False) -> MagicMock:
    script = MagicMock()
    script.get_current_head.return_value = "c"
    if fail:

        def failing() -> object:
            raise ValueError("no path")
            yield

        script.iterate_revisions.return_value = failing()
    else:
        script.iterate_revisions.return_value = iter(
            SimpleNamespace(revision=revision) for revision in revisions
        )
    return script


def test_a_database_at_head_does_not_wait() -> None:
    assert schema.is_behind("c", "c", _script(["c", "b"])) is False


def test_an_empty_database_waits() -> None:
    assert schema.is_behind(None, "c", _script(["c", "b"])) is True


def test_an_older_database_waits() -> None:
    assert schema.is_behind("b", "c", _script(["c", "b"])) is True


def test_an_unknown_or_rolled_back_database_does_not_wait() -> None:
    assert schema.is_behind("z", "c", _script(["c", "b"])) is False
    assert schema.is_behind("z", "c", _script([], fail=True)) is False


@pytest.mark.asyncio
async def test_wait_for_schema_returns_once_the_database_catches_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    versions = iter(["b", "c"])
    sleeps: list[float] = []

    async def version() -> str:
        return next(versions)

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr(schema, "migration_script", lambda: _script(["c", "b"]))
    monkeypatch.setattr(schema, "read_schema_version", version)
    monkeypatch.setattr(schema.asyncio, "sleep", sleep)

    await schema.wait_for_schema(timeout=10)

    assert sleeps == [2.0]


@pytest.mark.asyncio
async def test_wait_for_schema_gives_up_after_the_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def version() -> str:
        return "b"

    monkeypatch.setattr(schema, "migration_script", lambda: _script(["c", "b"]))
    monkeypatch.setattr(schema, "read_schema_version", version)

    await schema.wait_for_schema(timeout=0)


@pytest.mark.asyncio
async def test_wait_for_schema_survives_a_broken_migration_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken() -> None:
        raise RuntimeError("no alembic.ini")

    monkeypatch.setattr(schema, "migration_script", broken)

    await schema.wait_for_schema(timeout=0)
