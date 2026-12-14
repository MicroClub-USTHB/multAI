"""Storage cleanup may only delete a photo that can still be read from Drive.
On real Postgres, in a transaction that is rolled back."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from db.generated import photos as photo_queries

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("source", "synced", "due"),
    [
        ("drive", False, True),  # its original is on Drive
        ("direct", False, False),
        ("direct", True, True),
        ("member", False, False),  # MinIO holds the only copy
        ("member", True, True),
    ],
)
async def test_only_photos_with_a_drive_copy_are_due(
    source: str, synced: bool, due: bool
) -> None:
    engine = create_async_engine(
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    async with engine.connect() as conn:
        event_id = (
            await conn.execute(
                text(
                    "INSERT INTO events (name, event_code, event_date, end_date) VALUES "
                    "('old', :code, NOW() - INTERVAL '4000 days', "
                    "NOW() - INTERVAL '4000 days') RETURNING id"
                ),
                {"code": uuid.uuid4().hex},
            )
        ).scalar_one()
        photo_id = (
            await conn.execute(
                text(
                    "INSERT INTO photos (event_id, storage_key, status, source, "
                    "drive_synced_at) VALUES (:e, :k, 'approved', :s, "
                    "CASE WHEN CAST(:synced AS boolean) THEN NOW() END) RETURNING id"
                ),
                {"e": event_id, "k": uuid.uuid4().hex, "s": source, "synced": synced},
            )
        ).scalar_one()

        found = [
            p.id
            async for p in photo_queries.AsyncQuerier(
                conn
            ).list_photos_due_for_storage_cleanup(dollar_1="20")
        ]
        await conn.rollback()
    await engine.dispose()

    assert (photo_id in found) is due
