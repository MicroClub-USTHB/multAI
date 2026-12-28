"""Members answer or leave at the same moment, each in their own committed
transaction: nobody gets an error, and a photo everyone left has accepted is
published instead of waiting for ever."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.core.config import settings
from app.infra.database import _register_jsonb_codec
from app.service.account_deletion import AccountDeletionService
from app.service.photo_approval import PhotoApprovalService
from app.service.user_notification import UserNotificationService
from db.generated import member_uploads as upload_queries
from db.generated import notifications as notification_queries
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as face_queries
from db.generated import photo_reviews as review_queries
from db.generated import photos as photo_queries
from db.generated import session as session_queries
from db.generated import user as user_queries

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

PHOTOS = 40


def _approvals(conn: AsyncConnection) -> PhotoApprovalService:
    return PhotoApprovalService(
        photo_approval_querier=approval_queries.AsyncQuerier(conn),
        photo_querier=photo_queries.AsyncQuerier(conn),
        photo_face_querier=face_queries.AsyncQuerier(conn),
        photo_review_querier=review_queries.AsyncQuerier(conn),
        storage_service=AsyncMock(),
        variant_service=AsyncMock(),
        notification_service=_notifications(conn),
    )


def _notifications(conn: AsyncConnection) -> UserNotificationService:
    return UserNotificationService(
        notification_querier=notification_queries.AsyncQuerier(conn),
        notification_queue=AsyncMock(),
    )


@dataclass
class Event:
    engine: AsyncEngine
    sara: uuid.UUID
    omar: uuid.UUID
    lina: uuid.UUID
    photos: list[uuid.UUID]

    async def act(self, who: uuid.UUID, action: str) -> None:
        async with self.engine.connect() as conn:
            if action == "accept":
                await _approvals(conn).decide_many(user_id=who, decision="approved")
                await conn.commit()
                return
            service = AccountDeletionService(
                conn=conn,
                redis=AsyncMock(),
                user_querier=user_queries.AsyncQuerier(conn),
                session_querier=session_queries.AsyncQuerier(conn),
                photo_querier=photo_queries.AsyncQuerier(conn),
                photo_face_querier=face_queries.AsyncQuerier(conn),
                photo_approval_querier=approval_queries.AsyncQuerier(conn),
                photo_review_querier=review_queries.AsyncQuerier(conn),
                member_upload_querier=upload_queries.AsyncQuerier(conn),
                photo_approval_service=_approvals(conn),
                notification_service=_notifications(conn),
                auth_service=AsyncMock(),
                storage=AsyncMock(),
            )
            if action == "account":
                await service.delete_account(who)
            else:
                await service.delete_face(who)

    async def statuses(self) -> set[str]:
        async with self.engine.connect() as conn:
            rows = await conn.execute(
                text("SELECT DISTINCT status::text FROM photos WHERE id = ANY(:p)"),
                {"p": self.photos},
            )
            return {row[0] for row in rows}


@pytest.fixture
async def group() -> AsyncIterator[Event]:
    """Sara and Omar are asked about every photo, in opposite orders; Lina
    has accepted them all."""
    engine = create_async_engine(
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    sa_event.listen(engine.sync_engine, "connect", _register_jsonb_codec)
    async with engine.begin() as conn:
        event_id = (
            await conn.execute(
                text(
                    "INSERT INTO events (name, event_code, event_date) "
                    "VALUES ('Ideathon', :c, NOW()) RETURNING id"
                ),
                {"c": uuid.uuid4().hex},
            )
        ).scalar_one()
        members = [
            (
                await conn.execute(
                    text("INSERT INTO users (email) VALUES (:e) RETURNING id"),
                    {"e": f"{uuid.uuid4().hex}@example.com"},
                )
            ).scalar_one()
            for _ in range(3)
        ]
        photos = [
            (
                await conn.execute(
                    text(
                        "INSERT INTO photos (event_id, storage_key, status) "
                        "VALUES (:e, :k, 'pending') RETURNING id"
                    ),
                    {"e": event_id, "k": uuid.uuid4().hex},
                )
            ).scalar_one()
            for _ in range(PHOTOS)
        ]
        for member, order, decision in (
            (members[0], photos, "pending"),
            (members[1], photos[::-1], "pending"),
            (members[2], photos, "approved"),
        ):
            for photo_id in order:
                await conn.execute(
                    text(
                        "INSERT INTO photo_approvals (photo_id, user_id, decision) "
                        "VALUES (:p, :u, :d)"
                    ),
                    {"p": photo_id, "u": member, "d": decision},
                )
    try:
        yield Event(engine, *members, photos=photos)
    finally:
        async with engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM photos WHERE id = ANY(:p)"), {"p": photos}
            )
            await conn.execute(
                text("DELETE FROM users WHERE id = ANY(:u)"), {"u": members}
            )
            await conn.execute(
                text("DELETE FROM events WHERE id = :e"), {"e": event_id}
            )
        await engine.dispose()


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("account", "account"),
        ("face", "face"),
        ("account", "accept"),
        ("face", "accept"),
        ("accept", "accept"),
    ],
)
async def test_two_members_at_once(group: Event, first: str, second: str) -> None:
    await asyncio.gather(group.act(group.sara, first), group.act(group.omar, second))

    assert await group.statuses() == {"approved"}


async def test_everyone_leaves_at_once(group: Event) -> None:
    """Whoever is first, it ends without an error."""
    await asyncio.gather(
        *(group.act(who, "account") for who in (group.sara, group.omar, group.lina))
    )

    assert await group.statuses() <= {"approved", "pending"}
