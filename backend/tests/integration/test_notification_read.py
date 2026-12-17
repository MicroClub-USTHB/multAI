"""Unread notifications against a real database: a decided photo no longer
asks for approval, marking read never fails on one already read, and "mark
all read" has no size limit."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.infra.database import _register_jsonb_codec
from app.service.photo_approval import PhotoApprovalService
from app.service.user_notification import UserNotificationService
from db.generated import notifications as notification_queries
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_reviews as review_queries
from db.generated import photos as photo_queries

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

MIGRATION_SQL = (
    Path(__file__).parents[2]
    / "migrations/sql/up/read_decided_photo_approval_notifications.sql"
)


@dataclass
class Scene:
    conn: AsyncConnection
    notifications: UserNotificationService
    approvals: PhotoApprovalService
    event_id: uuid.UUID

    async def member(self) -> uuid.UUID:
        return (
            await self.conn.execute(
                text("INSERT INTO users (email) VALUES (:e) RETURNING id"),
                {"e": f"{uuid.uuid4().hex}@example.com"},
            )
        ).scalar_one()

    async def group_photo(self, *members: uuid.UUID) -> uuid.UUID:
        photo_id = (
            await self.conn.execute(
                text(
                    "INSERT INTO photos (event_id, storage_key, status) "
                    "VALUES (:e, :k, 'pending') RETURNING id"
                ),
                {"e": self.event_id, "k": f"events/{uuid.uuid4()}.jpg"},
            )
        ).scalar_one()
        for user_id in members:
            await self.conn.execute(
                text(
                    "INSERT INTO photo_approvals (photo_id, user_id, decision) "
                    "VALUES (:p, :u, 'pending')"
                ),
                {"p": photo_id, "u": user_id},
            )
        return photo_id

    async def summary(self, user_id: uuid.UUID, count: int) -> uuid.UUID:
        """What a member gets on joining an event: one notification for all
        the group photos they appear in, without a photo_id."""
        created = await notification_queries.AsyncQuerier(
            self.conn
        ).create_notification(
            user_id=user_id,
            type="photo_approval",
            payload={"title": "Group photos to review", "count": count},
        )
        assert created is not None
        return created.id

    async def notify(
        self, user_id: uuid.UUID, kind: str, photo_id: uuid.UUID | None = None
    ) -> uuid.UUID:
        # Through the app's own query, so the payload is stored as it is in
        # production (a JSON object, not a JSON string).
        created = await notification_queries.AsyncQuerier(
            self.conn
        ).create_notification(
            user_id=user_id,
            type=kind,
            payload={"photo_id": str(photo_id)} if photo_id else {},
        )
        assert created is not None
        return created.id

    async def unread(self, user_id: uuid.UUID) -> set[uuid.UUID]:
        rows = await self.conn.execute(
            text("SELECT id FROM notifications WHERE user_id = :u AND read_at IS NULL"),
            {"u": user_id},
        )
        return {row[0] for row in rows}


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    engine = create_async_engine(
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    sa_event.listen(engine.sync_engine, "connect", _register_jsonb_codec)
    async with engine.connect() as conn:
        event_id = (
            await conn.execute(
                text(
                    "INSERT INTO events (name, event_code, event_date) "
                    "VALUES ('Ideathon', :code, NOW()) RETURNING id"
                ),
                {"code": uuid.uuid4().hex},
            )
        ).scalar_one()
        notifications = UserNotificationService(
            notification_querier=notification_queries.AsyncQuerier(conn),
            notification_queue=AsyncMock(),
        )
        approvals = PhotoApprovalService(
            photo_approval_querier=approval_queries.AsyncQuerier(conn),
            photo_querier=photo_queries.AsyncQuerier(conn),
            photo_face_querier=photo_face_queries.AsyncQuerier(conn),
            photo_review_querier=review_queries.AsyncQuerier(conn),
            storage_service=AsyncMock(),
            variant_service=AsyncMock(),
            notification_service=notifications,
        )
        yield Scene(
            conn=conn,
            notifications=notifications,
            approvals=approvals,
            event_id=event_id,
        )
        await conn.rollback()
    await engine.dispose()


async def test_accepting_a_photo_closes_its_approval_notification(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    decided = await scene.group_photo(sara, omar)
    waiting = await scene.group_photo(sara, omar)
    asked = await scene.notify(sara, "photo_approval", decided)
    still_asked = await scene.notify(sara, "photo_approval", waiting)
    omar_asked = await scene.notify(omar, "photo_approval", decided)

    await scene.approvals.decide(photo_id=decided, user_id=sara, decision="approved")

    unread_sara = await scene.unread(sara)
    assert asked not in unread_sara
    # Only that photo, only that member.
    assert still_asked in unread_sara
    assert omar_asked in await scene.unread(omar)


async def test_accept_all_closes_every_approval_notification(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    photos = [await scene.group_photo(sara, omar) for _ in range(3)]
    for photo_id in photos:
        await scene.notify(sara, "photo_approval", photo_id)

    await scene.approvals.decide_many(
        user_id=sara, decision="approved", photo_ids=photos
    )

    assert await scene.unread(sara) == set()


async def test_the_join_summary_stays_until_nothing_waits(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    first = await scene.group_photo(sara, omar)
    second = await scene.group_photo(sara, omar)
    summary = await scene.summary(sara, 2)

    await scene.approvals.decide(photo_id=first, user_id=sara, decision="approved")
    assert summary in await scene.unread(sara)

    await scene.approvals.decide(photo_id=second, user_id=sara, decision="approved")
    assert summary not in await scene.unread(sara)


async def test_marking_read_skips_one_already_read(scene: Scene) -> None:
    sara = await scene.member()
    first = await scene.notify(sara, "photo_fully_approved")
    second = await scene.notify(sara, "photo_fully_approved")
    await scene.notifications.mark_notifications_as_read(
        notification_ids=[first], user_id=sara
    )

    # Before: 404 for the whole list as soon as one id was already read.
    marked = await scene.notifications.mark_notifications_as_read(
        notification_ids=[first, second], user_id=sara
    )

    assert [n.id for n in marked] == [second]
    assert await scene.unread(sara) == set()


async def test_marking_read_ignores_someone_elses_notification(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    hers = await scene.notify(sara, "face_match")
    his = await scene.notify(omar, "face_match")

    await scene.notifications.mark_notifications_as_read(
        notification_ids=[hers, his], user_id=sara
    )

    assert await scene.unread(sara) == set()
    assert his in await scene.unread(omar)


async def test_mark_all_read_has_no_size_limit(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    for _ in range(150):
        await scene.notify(sara, "photo_fully_approved")
    his = await scene.notify(omar, "photo_fully_approved")

    assert await scene.notifications.mark_all_read(user_id=sara) == 150
    assert await scene.unread(sara) == set()
    assert his in await scene.unread(omar)


async def test_migration_reads_only_the_approvals_already_decided(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    decided = await scene.group_photo(sara, omar)
    waiting = await scene.group_photo(sara, omar)
    await scene.conn.execute(
        text(
            "UPDATE photo_approvals SET decision = 'approved', decided_at = NOW() "
            "WHERE photo_id = :p AND user_id = :u"
        ),
        {"p": decided, "u": sara},
    )
    stale = await scene.notify(sara, "photo_approval", decided)
    live = await scene.notify(sara, "photo_approval", waiting)
    other_kind = await scene.notify(sara, "photo_fully_approved", decided)
    # Sara still has a photo waiting: her join summary stays.
    summary_waiting = await scene.summary(sara, 2)
    # Omar has nothing waiting once his only photo is decided.
    omar_photo = await scene.group_photo(omar)
    await scene.conn.execute(
        text(
            "UPDATE photo_approvals SET decision = 'approved', decided_at = NOW() "
            "WHERE user_id = :u"
        ),
        {"u": omar},
    )
    summary_done = await scene.summary(omar, 1)
    omar_stale = await scene.notify(omar, "photo_approval", omar_photo)

    # The whole file at once, as the migration runs it.
    raw = await scene.conn.get_raw_connection()
    await raw.driver_connection.execute(MIGRATION_SQL.read_text())

    unread = await scene.unread(sara)
    assert stale not in unread
    assert live in unread
    assert other_kind in unread
    assert summary_waiting in unread
    assert await scene.unread(omar) & {summary_done, omar_stale} == set()
