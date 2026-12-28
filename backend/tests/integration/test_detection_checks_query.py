"""How many times face detection looked at each photo, as the staff list reads
it on a real Postgres, in a transaction that is rolled back."""

import uuid

import pytest
from sqlalchemy import text

from db.generated import photos as photo_queries

pytestmark = pytest.mark.integration


@pytest.fixture
async def conn():
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.core.config import settings

    url = (
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        try:
            yield connection
        finally:
            await transaction.rollback()
    await engine.dispose()


@pytest.mark.asyncio
async def test_the_staff_list_says_how_many_times_each_photo_was_checked(conn):
    event_id = (
        await conn.execute(
            text(
                "INSERT INTO events (name, event_code, event_date) "
                "VALUES ('test', :code, NOW()) RETURNING id"
            ),
            {"code": uuid.uuid4().hex},
        )
    ).scalar_one()
    expected: dict[uuid.UUID, int] = {}
    for job, checks in (
        (None, 0),
        (("face_detection", "completed"), 1),
        (("face_recheck", "pending"), 1),
        (("face_recheck", "completed"), 2),
    ):
        photo_id = (
            await conn.execute(
                text(
                    "INSERT INTO photos (event_id, storage_key) "
                    "VALUES (:e, :k) RETURNING id"
                ),
                {"e": event_id, "k": uuid.uuid4().hex},
            )
        ).scalar_one()
        if job is not None:
            await conn.execute(
                text(
                    "INSERT INTO processing_jobs (photo_id, job_type, status) "
                    "VALUES (:p, :t, CAST(:s AS processing_job_status))"
                ),
                {"p": photo_id, "t": job[0], "s": job[1]},
            )
        expected[photo_id] = checks

    rows = photo_queries.AsyncQuerier(conn).list_event_photos_for_staff(
        event_id=event_id, limit=10, offset=0
    )

    assert {row.id: row.checks async for row in rows} == expected
