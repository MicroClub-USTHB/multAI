"""The approval timeout publishes unanswered group photos, and nothing else.

An approved photo with no stored face is open to every participant of its
event, so a photo whose analysis never stored one must not time out.

Real PostgreSQL. Everything runs in one transaction that is rolled back.
"""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from db.generated import photo_approvals as approval_queries
from db.generated import photos as photo_queries

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


@pytest.fixture
async def conn() -> AsyncIterator[AsyncConnection]:
    engine = create_async_engine(
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    async with engine.connect() as connection:
        yield connection
        await connection.rollback()
    await engine.dispose()


@dataclass
class OldPhoto:
    """A pending photo uploaded before the timeout, and two participants."""

    conn: AsyncConnection
    id: uuid.UUID
    asked: uuid.UUID
    outsider: uuid.UUID

    async def add_job(self, job_type: str, status: str) -> None:
        await self.conn.execute(
            text(
                "INSERT INTO processing_jobs (photo_id, job_type, status) "
                "VALUES (:p, :t, CAST(:s AS processing_job_status))"
            ),
            {"p": self.id, "t": job_type, "s": status},
        )

    async def expire(self) -> list[uuid.UUID]:
        approvals = approval_queries.AsyncQuerier(self.conn)
        return [i async for i in approvals.expire_stale_approvals(timeout_days=7)]

    async def status(self) -> str:
        result = await self.conn.execute(
            text("SELECT status::text FROM photos WHERE id = :p"), {"p": self.id}
        )
        return str(result.scalar_one())

    async def can_open(self, user_id: uuid.UUID) -> bool:
        photos = photo_queries.AsyncQuerier(self.conn)
        return bool(
            await photos.is_event_photo_for_member(user_id=user_id, photo_id=self.id)
        )


@pytest.fixture
async def photo(conn: AsyncConnection) -> OldPhoto:
    async def insert(sql: str, **params: object) -> uuid.UUID:
        return uuid.UUID(str((await conn.execute(text(sql), params)).scalar_one()))

    event_id = await insert(
        "INSERT INTO events (name, event_code, event_date, status) "
        "VALUES ('Hackathon', :c, now(), 'scheduled') RETURNING id",
        c=uuid.uuid4().hex[:8],
    )
    users = []
    for _ in range(2):
        user_id = await insert(
            "INSERT INTO users (email) VALUES (:e) RETURNING id",
            e=f"{uuid.uuid4()}@test.com",
        )
        await conn.execute(
            text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
            {"e": event_id, "u": user_id},
        )
        users.append(user_id)
    photo_id = await insert(
        "INSERT INTO photos (event_id, storage_key, status, created_at) "
        "VALUES (:e, :k, 'pending', now() - interval '8 days') RETURNING id",
        e=event_id,
        k=f"test/{uuid.uuid4()}.jpg",
    )
    return OldPhoto(conn=conn, id=photo_id, asked=users[0], outsider=users[1])


@pytest.mark.parametrize(
    "job",
    [
        pytest.param(None, id="never-queued"),
        pytest.param(("face_recheck", "pending"), id="awaiting-second-check"),
        # Also a file that is not a readable image.
        pytest.param(("face_detection", "failed"), id="failed"),
        # Matching errors used to be swallowed and the job completed anyway.
        pytest.param(("face_detection", "completed"), id="error-swallowed"),
    ],
)
async def test_a_photo_with_no_stored_face_never_times_out(
    photo: OldPhoto, job: tuple[str, str] | None
) -> None:
    if job is not None:
        await photo.add_job(*job)

    assert photo.id not in await photo.expire()

    assert await photo.status() == "pending"
    assert not await photo.can_open(photo.outsider)


async def test_an_unanswered_group_photo_still_times_out(photo: OldPhoto) -> None:
    await photo.add_job("face_detection", "completed")
    await photo.conn.execute(
        text(
            "INSERT INTO photo_faces (photo_id, face_index, embedding) "
            "VALUES (:p, 0, CAST(:e AS vector))"
        ),
        {"p": photo.id, "e": "[" + ",".join(["0.1"] * 512) + "]"},
    )
    approvals = approval_queries.AsyncQuerier(photo.conn)
    await approvals.create_photo_approval(
        photo_id=photo.id, user_id=photo.asked, decision="pending"
    )

    assert photo.id in await photo.expire()

    assert await photo.status() == "approved"
    decisions = [
        a.decision
        async for a in approvals.get_photo_approvals_by_photo_id(photo_id=photo.id)
    ]
    assert decisions == ["approved"]
    assert not await photo.can_open(photo.outsider)
