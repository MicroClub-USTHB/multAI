"""Wait for the database migration this code expects, briefly, at startup.

Watchtower recreates the API and the workers independently. The API applies
pending migrations before serving, but a worker can be recreated before that
finishes, so for a few seconds it runs new queries against the old schema (or
old queries against the new one). Waiting on startup turns those transient
errors into a short delay. The wait is best effort: on timeout or an unknown
revision the worker starts anyway, exactly as before.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.core.logger import logger
from app.infra.database import engine

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_TIMEOUT_SECONDS = 60.0
_INTERVAL_SECONDS = 2.0


def migration_script() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(_BACKEND_ROOT / "alembic.ini")))


def is_behind(current: str | None, head: str, script: ScriptDirectory) -> bool:
    """True when the database revision is an ancestor of the code's head.

    A database at an unknown or newer revision (a rollback) must not block.
    """
    if current == head:
        return False
    if current is None:
        return True
    try:
        revisions = script.iterate_revisions(head, "base")
        return any(revision.revision == current for revision in revisions)
    except Exception:
        return False


async def read_schema_version() -> str | None:
    try:
        async with engine.connect() as conn:
            return await conn.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:
        return None


async def wait_for_schema(timeout: float = _TIMEOUT_SECONDS) -> None:
    try:
        script = migration_script()
        head = script.get_current_head()
    except Exception as exc:
        logger.warning("Could not read the migration head: %s", exc)
        return
    if head is None:
        return

    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    waiting = False
    while True:
        current = await read_schema_version()
        if not is_behind(current, head, script):
            return
        if loop.time() >= deadline:
            logger.warning(
                "Database is at migration %s but the code expects %s; starting anyway",
                current,
                head,
            )
            return
        if not waiting:
            logger.info(
                "Waiting for the database migration to %s (currently %s)",
                head,
                current,
            )
            waiting = True
        await asyncio.sleep(_INTERVAL_SECONDS)
