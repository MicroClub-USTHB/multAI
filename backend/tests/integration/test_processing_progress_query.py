"""GetEventProcessingProgress on a real Postgres, in a transaction rolled back."""

import uuid

import pytest
from sqlalchemy import text

from db.generated import stats as stats_queries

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


async def _scalar(conn, sql: str, **params):
    return (await conn.execute(text(sql), params)).scalar_one()


async def _photo(conn, event_id, status="pending", jobs=(), faces=0):
    photo_id = await _scalar(
        conn,
        "INSERT INTO photos (event_id, storage_key, status) "
        "VALUES (:e, :k, CAST(:s AS photo_status)) RETURNING id",
        e=event_id,
        k=uuid.uuid4().hex,
        s=status,
    )
    for job_status, minutes_ago in jobs:
        await conn.execute(
            text(
                "INSERT INTO processing_jobs (photo_id, job_type, status, completed_at) "
                "VALUES (:p, 'face', CAST(:s AS processing_job_status), "
                "CASE WHEN :s = 'completed' "
                "THEN NOW() - make_interval(mins => :m) END)"
            ),
            {"p": photo_id, "s": job_status, "m": minutes_ago},
        )
    for index in range(faces):
        await conn.execute(
            text(
                "INSERT INTO photo_faces (photo_id, face_index, embedding) "
                "VALUES (:p, :i, CAST(:v AS vector))"
            ),
            {"p": photo_id, "i": index, "v": "[" + ",".join(["0.1"] * 512) + "]"},
        )


async def test_counts_each_photo_once_by_where_it_is(conn) -> None:
    event_id = await _scalar(
        conn,
        "INSERT INTO events (name, event_code, event_date) "
        "VALUES ('progress test', :c, NOW() + INTERVAL '100 years') RETURNING id",
        c=uuid.uuid4().hex,
    )
    await _photo(conn, event_id, "approved", [("completed", 2)], faces=2)
    # Failed once, then analysed: counts as analysed only.
    await _photo(
        conn, event_id, "approved", [("failed", 0), ("completed", 30)], faces=1
    )
    await _photo(conn, event_id, "pending", [("failed", 0)])
    await _photo(conn, event_id, "pending")
    await _photo(conn, event_id, "rejected")
    staff_id = await _scalar(
        conn,
        "INSERT INTO staff_users (email, password) VALUES (:m, 'x') RETURNING id",
        m=f"{uuid.uuid4().hex}@test.local",
    )
    # An import copying its photos: 10 in the folder, 4 copied, 6 to go.
    await conn.execute(
        text(
            "INSERT INTO upload_request_groups (event_id, requested_by, status, "
            "total_photo_count, processed_photo_count, processing_status) "
            "VALUES (:e, :s, 'approved', 10, 4, 'running')"
        ),
        {"e": event_id, "s": staff_id},
    )

    rows = [
        row
        async for row in stats_queries.AsyncQuerier(
            conn
        ).get_event_processing_progress()
        if row.event_id == event_id
    ]

    assert len(rows) == 1
    row = rows[0]
    assert (row.imported, row.rejected, row.analysed, row.failed) == (5, 1, 2, 1)
    assert row.faces == 3
    assert row.analysed_last_10_min == 1
    assert row.last_analysed_at is not None
    assert row.to_import == 6
