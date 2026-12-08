"""One approval per (photo, user): both insert paths, and the migration.

Needs the integration infrastructure (Postgres) like the other tests in this
folder. Everything is rolled back, so it leaves no rows behind.
"""

import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.infra.database import engine
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as face_queries

pytestmark = pytest.mark.integration

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "migrations/sql/up/add_photo_approval_uniqueness.sql"
)
EMBEDDING = "[" + ", ".join(["0.1"] * 512) + "]"


@pytest.fixture(autouse=True)
async def _fresh_pool():
    # pytest-asyncio gives every test its own event loop; a connection cached
    # from the previous loop cannot be reused, so start and end with none.
    await engine.dispose()
    yield
    await engine.dispose()


async def _seed(conn: AsyncConnection) -> tuple[uuid.UUID, uuid.UUID]:
    staff_id, event_id, photo_id, user_id = (uuid.uuid4() for _ in range(4))
    await conn.execute(
        text(
            "INSERT INTO staff_users (id, email, password, role) "
            "VALUES (:id, :email, 'hash', 'admin')"
        ),
        {"id": staff_id, "email": f"uniq-{staff_id}@test.com"},
    )
    await conn.execute(
        text(
            "INSERT INTO events (id, name, event_code, event_date, status, created_by) "
            "VALUES (:id, 'Uniqueness', :code, NOW(), 'draft', :staff)"
        ),
        {"id": event_id, "code": f"UQ-{str(event_id)[:8]}", "staff": staff_id},
    )
    await conn.execute(
        text(
            "INSERT INTO photos (id, event_id, storage_key, visibility, status) "
            "VALUES (:id, :event, 'uniq/test.jpg', 'private', 'pending')"
        ),
        {"id": photo_id, "event": event_id},
    )
    await conn.execute(
        text(
            "INSERT INTO users (id, email, hashed_password, face_embedding) "
            "VALUES (:id, :email, 'hash', :emb)"
        ),
        {"id": user_id, "email": f"uniq-{user_id}@test.com", "emb": EMBEDDING},
    )
    await conn.execute(
        text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
        {"e": event_id, "u": user_id},
    )
    return photo_id, user_id


async def _count(conn: AsyncConnection, photo_id: uuid.UUID, user_id: uuid.UUID) -> int:
    return int(
        (
            await conn.execute(
                text(
                    "SELECT count(*) FROM photo_approvals "
                    "WHERE photo_id = :p AND user_id = :u"
                ),
                {"p": photo_id, "u": user_id},
            )
        ).scalar()
        or 0
    )


async def test_face_insert_creates_one_approval_per_user() -> None:
    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            photo_id, user_id = await _seed(conn)
            querier = face_queries.AsyncQuerier(conn)
            params = face_queries.InsertPhotoFaceWithApprovalParams(
                photo_id=photo_id,
                face_index=0,
                column_3=EMBEDDING,
                face_embedding=0.5,
                bbox=None,
                decision="pending",
            )
            first = await querier.insert_photo_face_with_approval(params)
            # a second face in the same photo matching the same member
            second = await querier.insert_photo_face_with_approval(
                face_queries.InsertPhotoFaceWithApprovalParams(
                    photo_id=photo_id,
                    face_index=1,
                    column_3=EMBEDDING,
                    face_embedding=0.5,
                    bbox=None,
                    decision="pending",
                )
            )
            assert first is not None
            assert second is None
            assert await _count(conn, photo_id, user_id) == 1
        finally:
            await trans.rollback()


async def test_approval_insert_creates_one_row_per_user() -> None:
    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            photo_id, user_id = await _seed(conn)
            querier = approval_queries.AsyncQuerier(conn)
            first = await querier.create_photo_approval(
                photo_id=photo_id, user_id=user_id, decision="pending"
            )
            second = await querier.create_photo_approval(
                photo_id=photo_id, user_id=user_id, decision="pending"
            )
            assert first is not None
            assert second is None
            assert await _count(conn, photo_id, user_id) == 1
        finally:
            await trans.rollback()


async def test_migration_keeps_the_decided_row_and_builds_the_index() -> None:
    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            photo_id, user_id = await _seed(conn)
            await conn.execute(text("DROP INDEX idx_photo_approvals_photo_user"))
            await conn.execute(
                text(
                    "INSERT INTO photo_approvals (photo_id, user_id, decision, decided_at) "
                    "VALUES (:p, :u, 'pending', NOW() - INTERVAL '2 hours'), "
                    "       (:p, :u, 'pending', NOW() - INTERVAL '1 hour'), "
                    "       (:p, :u, 'rejected', NOW())"
                ),
                {"p": photo_id, "u": user_id},
            )

            for statement in MIGRATION.read_text().split(";"):
                if statement.strip():
                    await conn.execute(text(statement))

            decisions = [
                row[0]
                for row in (
                    await conn.execute(
                        text(
                            "SELECT decision FROM photo_approvals "
                            "WHERE photo_id = :p AND user_id = :u"
                        ),
                        {"p": photo_id, "u": user_id},
                    )
                ).fetchall()
            ]
            assert decisions == ["rejected"]
        finally:
            await trans.rollback()
