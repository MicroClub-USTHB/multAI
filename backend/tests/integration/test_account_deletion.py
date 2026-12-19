"""A member deletes their account, or only their face, against a real
database: nothing of theirs stays, the others keep their photos, and leaving
never publishes a photo they had refused."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy import event as sa_event
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.core.securite import hash_password
from app.infra.database import _register_jsonb_codec
from app.service.account_deletion import AccountDeletionService
from app.service.past_photo_match import PastPhotoMatchService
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

FACE = "[" + ",".join(["1"] + ["0"] * 511) + "]"


@dataclass
class Scene:
    conn: AsyncConnection
    service: AccountDeletionService
    approvals: PhotoApprovalService
    past_photos: PastPhotoMatchService
    redis: AsyncMock
    auth: AsyncMock
    storage: AsyncMock
    commit: AsyncMock
    event_id: uuid.UUID

    async def scalar(self, sql: str, **params: Any) -> Any:
        return (await self.conn.execute(text(sql), params)).scalar()

    async def member(self, password: str | None = None) -> uuid.UUID:
        user_id: uuid.UUID = await self.scalar(
            "INSERT INTO users (email, face_embedding, avatar_key, hashed_password) "
            "VALUES (:e, CAST(:f AS vector), 'avatar', :p) RETURNING id",
            e=f"{uuid.uuid4().hex}@example.com",
            f=FACE,
            p=hash_password(password) if password else None,
        )
        await self.conn.execute(
            text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
            {"e": self.event_id, "u": user_id},
        )
        return user_id

    async def group_photo(self, *members: uuid.UUID) -> uuid.UUID:
        photo_id: uuid.UUID = await self.scalar(
            "INSERT INTO photos (event_id, storage_key, status) "
            "VALUES (:e, :k, 'pending') RETURNING id",
            e=self.event_id,
            k=f"events/{uuid.uuid4()}.jpg",
        )
        for user_id in members:
            await self.conn.execute(
                text(
                    "INSERT INTO photo_approvals (photo_id, user_id, decision) "
                    "VALUES (:p, :u, 'pending')"
                ),
                {"p": photo_id, "u": user_id},
            )
        return photo_id

    async def own_photo(self, user_id: uuid.UUID) -> uuid.UUID:
        photo_id = await self.group_photo()
        await self.conn.execute(
            text("UPDATE photos SET status = 'approved' WHERE id = :p"), {"p": photo_id}
        )
        face_id = await self.scalar(
            "INSERT INTO photo_faces (photo_id, face_index, embedding) "
            "VALUES (:p, 0, CAST(:f AS vector)) RETURNING id",
            p=photo_id,
            f=FACE,
        )
        await self.conn.execute(
            text(
                "INSERT INTO face_matches (photo_face_id, user_id, confidence) "
                "VALUES (:f, :u, 0.1)"
            ),
            {"f": face_id, "u": user_id},
        )
        return photo_id

    async def session(self, user_id: uuid.UUID) -> uuid.UUID:
        device_id = await self.scalar(
            "INSERT INTO user_devices (user_id, physical_device_id) "
            "VALUES (:u, :d) RETURNING id",
            u=user_id,
            d=uuid.uuid4(),
        )
        session_id: uuid.UUID = await self.scalar(
            "INSERT INTO user_sessions "
            "(user_id, device_id, idle_expires_at, absolute_expires_at) "
            "VALUES (:u, :d, NOW() + INTERVAL '1 day', NOW() + INTERVAL '1 day') "
            "RETURNING id",
            u=user_id,
            d=device_id,
        )
        return session_id

    async def upload(self, user_id: uuid.UUID, status: str) -> str:
        key = f"staging/member-uploads/{uuid.uuid4()}.jpg"
        await self.conn.execute(
            text(
                "INSERT INTO member_uploads "
                "(user_id, event_id, storage_key, filename, content_type, status) "
                "VALUES (:u, :e, :k, 'a.jpg', 'image/jpeg', :s)"
            ),
            {"u": user_id, "e": self.event_id, "k": key, "s": status},
        )
        return key

    async def decide(self, user: uuid.UUID, photo: uuid.UUID, decision: str) -> str:
        return await self.approvals.decide(
            photo_id=photo, user_id=user, decision=decision
        )

    async def status(self, photo_id: uuid.UUID) -> str:
        return str(
            await self.scalar("SELECT status FROM photos WHERE id = :p", p=photo_id)
        )

    async def open_review(self, photo_id: uuid.UUID) -> bool:
        return bool(
            await self.scalar(
                "SELECT EXISTS (SELECT 1 FROM photo_reviews "
                "WHERE photo_id = :p AND status = 'pending')",
                p=photo_id,
            )
        )

    async def exists(self, user_id: uuid.UUID) -> bool:
        return bool(
            await self.scalar("SELECT EXISTS (SELECT 1 FROM users WHERE id = :u)", u=user_id)
        )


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
        approval_querier = approval_queries.AsyncQuerier(conn)
        faces = face_queries.AsyncQuerier(conn)
        reviews = review_queries.AsyncQuerier(conn)
        photos = photo_queries.AsyncQuerier(conn)
        approvals = PhotoApprovalService(
            photo_approval_querier=approval_querier,
            photo_querier=photos,
            photo_face_querier=faces,
            photo_review_querier=reviews,
            storage_service=AsyncMock(),
            variant_service=AsyncMock(),
            notification_service=notifications,
        )
        redis, auth, storage = AsyncMock(), AsyncMock(), AsyncMock()
        # The real commit would keep the rows of the test.
        commit = AsyncMock()
        yield Scene(
            conn=conn,
            service=AccountDeletionService(
                conn=MagicMock(commit=commit),
                redis=redis,
                user_querier=user_queries.AsyncQuerier(conn),
                session_querier=session_queries.AsyncQuerier(conn),
                photo_querier=photos,
                photo_face_querier=faces,
                photo_approval_querier=approval_querier,
                photo_review_querier=reviews,
                member_upload_querier=upload_queries.AsyncQuerier(conn),
                photo_approval_service=approvals,
                notification_service=notifications,
                auth_service=auth,
                storage=storage,
            ),
            approvals=approvals,
            past_photos=PastPhotoMatchService(
                photo_face_querier=faces,
                photo_approval_querier=approval_querier,
                photo_querier=photos,
                photo_review_querier=reviews,
                notification_service=AsyncMock(),
            ),
            redis=redis,
            auth=auth,
            storage=storage,
            commit=commit,
            event_id=event_id,
        )
        await conn.rollback()
    await engine.dispose()


async def test_nothing_of_the_member_stays(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    session_id = await scene.session(sara)
    own = await scene.own_photo(sara)
    await scene.group_photo(sara, omar)
    pending = await scene.upload(sara, "pending")
    await scene.upload(sara, "approved")
    others = await scene.upload(omar, "pending")

    await scene.service.delete_account(sara)

    # Every table that points to a member, so a new one cannot be forgotten.
    tables = (
        await scene.conn.execute(
            text(
                "SELECT c.conrelid::regclass::text, a.attname FROM pg_constraint c "
                "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
                "WHERE c.contype = 'f' AND c.confrelid = 'public.users'::regclass"
            )
        )
    ).all()
    assert len(tables) > 10
    for table, column in tables:
        left = await scene.scalar(
            f"SELECT COUNT(*) FROM {table} WHERE {column} = :u", u=sara
        )
        assert left == 0, table
    assert not await scene.exists(sara)

    scene.commit.assert_awaited_once()
    dropped = {call.args[0] for call in scene.redis.delete.await_args_list}
    assert dropped == {f"session:{session_id}", f"user_onboarded:{sara}"}
    scene.storage.delete_storage_key.assert_awaited_once_with(pending)
    scene.auth.delete_avatar_bytes.assert_awaited_once_with(avatar_key="avatar")

    # The event keeps its photo, Omar keeps everything.
    assert await scene.status(own) == "approved"
    assert await scene.exists(omar)
    assert await scene.scalar(
        "SELECT COUNT(*) FROM member_uploads WHERE storage_key = :k", k=others
    )


async def test_files_and_caches_stay_when_the_rows_do(scene: Scene) -> None:
    sara = await scene.member()
    await scene.session(sara)
    await scene.upload(sara, "pending")
    scene.commit.side_effect = RuntimeError("database gone")

    with pytest.raises(RuntimeError):
        await scene.service.delete_account(sara)

    scene.redis.delete.assert_not_awaited()
    scene.storage.delete_storage_key.assert_not_awaited()
    scene.auth.delete_avatar_bytes.assert_not_awaited()


async def test_a_cache_or_a_file_that_resists_is_not_an_error(scene: Scene) -> None:
    sara = await scene.member()
    await scene.session(sara)
    await scene.upload(sara, "pending")
    scene.redis.delete.side_effect = RuntimeError("redis down")
    scene.storage.delete_storage_key.side_effect = RuntimeError("storage down")

    await scene.service.delete_account(sara)

    assert not await scene.exists(sara)


@pytest.mark.parametrize("leave", ["account", "face"])
async def test_group_photos_stop_waiting_for_them(scene: Scene, leave: str) -> None:
    sara, omar = await scene.member(), await scene.member()
    accepted = await scene.group_photo(sara, omar)
    await scene.decide(omar, accepted, "approved")
    still_asked = await scene.group_photo(sara, omar)
    alone = await scene.group_photo(sara)

    if leave == "account":
        await scene.service.delete_account(sara)
    else:
        await scene.service.delete_face(sara)

    assert await scene.status(accepted) == "approved"
    assert await scene.status(still_asked) == "pending"
    # Nobody accepted this one: leaving must not publish it.
    assert await scene.status(alone) == "pending"


async def test_a_photo_they_refused_waits_for_the_team(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    refused = await scene.group_photo(sara, omar)
    await scene.decide(sara, refused, "rejected")

    await scene.service.delete_account(sara)
    assert await scene.open_review(refused)

    # Omar saying yes must not cancel what Sara asked.
    assert await scene.decide(omar, refused, "approved") == "in_review"
    assert await scene.status(refused) == "pending"
    assert await scene.open_review(refused)


async def test_their_refusal_holds_even_if_another_asked_first(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    refused = await scene.group_photo(sara, omar)
    await scene.decide(omar, refused, "rejected")
    await scene.decide(sara, refused, "rejected")

    await scene.service.delete_account(sara)

    assert await scene.decide(omar, refused, "approved") == "in_review"
    assert await scene.status(refused) == "pending"


async def test_leaving_does_not_publish_what_a_former_member_refused(
    scene: Scene,
) -> None:
    sara, omar, lina = [await scene.member() for _ in range(3)]
    refused = await scene.group_photo(sara, omar, lina)
    await scene.decide(sara, refused, "rejected")
    await scene.decide(omar, refused, "approved")
    await scene.service.delete_account(sara)

    # Retaking a face, then removing it: both drop Lina's pending answer.
    await scene.past_photos.forget_user(lina)
    assert await scene.status(refused) == "pending"
    await scene.conn.execute(
        text(
            "INSERT INTO photo_approvals (photo_id, user_id, decision) "
            "VALUES (:p, :u, 'pending')"
        ),
        {"p": refused, "u": lina},
    )
    await scene.service.delete_face(lina)
    assert await scene.status(refused) == "pending"
    assert await scene.open_review(refused)


async def test_a_member_still_here_can_change_their_mind(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    photo = await scene.group_photo(sara, omar)
    await scene.decide(sara, photo, "rejected")
    await scene.decide(omar, photo, "approved")

    assert await scene.decide(sara, photo, "approved") == "approved"
    assert not await scene.open_review(photo)


async def test_removing_the_face_keeps_the_account(scene: Scene) -> None:
    sara, omar = await scene.member(), await scene.member()
    await scene.session(sara)
    own = await scene.own_photo(sara)
    waiting = await scene.group_photo(sara, omar)
    refused = await scene.group_photo(sara, omar)
    await scene.decide(sara, refused, "rejected")
    await notification_queries.AsyncQuerier(scene.conn).create_notification(
        user_id=sara, type="photo_approval", payload={"photo_id": str(waiting)}
    )

    await scene.service.delete_face(sara)

    count = scene.scalar
    assert await count("SELECT face_embedding IS NULL FROM users WHERE id = :u", u=sara)
    assert not await count("SELECT COUNT(*) FROM face_matches WHERE user_id = :u", u=sara)
    assert await count("SELECT COUNT(*) FROM user_sessions WHERE user_id = :u", u=sara)
    assert await count("SELECT COUNT(*) FROM event_participants WHERE user_id = :u", u=sara)
    assert not await count(
        "SELECT COUNT(*) FROM notifications WHERE user_id = :u "
        "AND type = 'photo_approval' AND read_at IS NULL",
        u=sara,
    )
    # Their refusal is a choice, not face data: it stands.
    assert await scene.open_review(refused)
    assert await scene.status(own) == "approved"
    scene.redis.delete.assert_awaited_once_with(f"user_onboarded:{sara}")

    # Again, from another tab: nothing left to do, no error.
    await scene.service.delete_face(sara)


async def test_password_is_asked_only_where_there_is_one(scene: Scene) -> None:
    sara, mcid = await scene.member("Correct-Horse1"), await scene.member()

    await scene.service.check_password(sara, "Correct-Horse1")
    await scene.service.check_password(mcid, None)
    for password, status in ((None, 400), ("", 400), ("wrong", 403)):
        with pytest.raises(HTTPException) as error:
            await scene.service.check_password(sara, password)
        assert error.value.status_code == status


async def test_an_unknown_member_is_a_404(scene: Scene) -> None:
    for leave in (scene.service.delete_account, scene.service.delete_face):
        with pytest.raises(HTTPException) as error:
            await leave(uuid.uuid4())
        assert error.value.status_code == 404
