"""A doubtful face that turns out to be a member: the photo is theirs, so it
leaves the staff review and is never shown to the whole event. On real
Postgres, in a transaction that is rolled back."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.service.past_photo_match import PastPhotoMatchService
from db.generated import event_participant as participant_queries
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as face_queries
from db.generated import photos as photo_queries

pytestmark = pytest.mark.integration

FACE = "[" + ",".join(["0.1"] * 512) + "]"
OTHER_FACE = "[" + ",".join(["0.1", "-0.1"] * 256) + "]"


@dataclass
class Scene:
    conn: AsyncConnection
    photos: photo_queries.AsyncQuerier
    event: uuid.UUID
    lina: uuid.UUID  # on the photos, enrolls after the event
    other: uuid.UUID  # joined the event, on no photo

    async def doubtful_photo(self, faces: int = 1) -> uuid.UUID:
        photo = (
            await self.conn.execute(
                text(
                    "INSERT INTO photos (event_id, storage_key) "
                    "VALUES (:e, :k) RETURNING id"
                ),
                {"e": self.event, "k": uuid.uuid4().hex},
            )
        ).scalar_one()
        for index in range(faces):
            await self.conn.execute(
                text(
                    "INSERT INTO photo_faces (photo_id, face_index, embedding) "
                    "VALUES (:p, :i, CAST(:f AS vector))"
                ),
                {"p": photo, "i": index, "f": FACE if index == 0 else OTHER_FACE},
            )
        await self.photos.mark_photo_low_confidence_private(id=photo)
        return photo

    async def publish(self, photo: uuid.UUID) -> uuid.UUID | None:
        return await self.photos.resolve_low_confidence_photo_review(
            photo_id=photo, event_id=self.event, visibility="public"
        )

    async def lina_enrolls(self) -> None:
        await self.conn.execute(
            text("UPDATE users SET face_embedding = CAST(:f AS vector) WHERE id = :u"),
            {"f": FACE, "u": self.lina},
        )
        await PastPhotoMatchService(
            photo_face_querier=face_queries.AsyncQuerier(self.conn),
            photo_approval_querier=approval_queries.AsyncQuerier(self.conn),
            photo_querier=self.photos,
            photo_review_querier=AsyncMock(),
            notification_service=AsyncMock(),
        ).match_user(self.lina)

    async def needs_a_look(self) -> int | None:
        return await self.photos.count_event_photos_needing_review(event_id=self.event)

    async def sees(self, user: uuid.UUID, photo: uuid.UUID) -> bool:
        main = {
            p.id
            async for p in self.photos.list_user_photos(
                photo_queries.ListUserPhotosParams(
                    user_id=user,
                    column_2=None,  # type: ignore[arg-type]
                    column_3="desc",
                    limit=50,
                    offset=0,
                )
            )
        }
        event = {
            p.id
            async for p in self.photos.list_event_photos_for_user(
                photo_queries.ListEventPhotosForUserParams(
                    user_id=user,
                    event_id=self.event,
                    column_3="desc",
                    limit=50,
                    offset=0,
                )
            )
        }
        assert (photo in main) == (photo in event)
        return photo in main


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    engine = create_async_engine(
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    async with engine.connect() as conn:
        event = (
            await conn.execute(
                text(
                    "INSERT INTO events (name, event_code, event_date) "
                    "VALUES ('test', :c, NOW()) RETURNING id"
                ),
                {"c": uuid.uuid4().hex},
            )
        ).scalar_one()
        members = []
        for _ in range(2):
            member = (
                await conn.execute(
                    text("INSERT INTO users (email) VALUES (:e) RETURNING id"),
                    {"e": f"{uuid.uuid4().hex}@test.com"},
                )
            ).scalar_one()
            await conn.execute(
                text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
                {"e": event, "u": member},
            )
            members.append(member)
        yield Scene(conn, photo_queries.AsyncQuerier(conn), event, *members)
        await conn.rollback()
    await engine.dispose()


async def test_a_recognised_member_takes_the_photo_out_of_the_review(
    scene: Scene,
) -> None:
    photo = await scene.doubtful_photo()
    assert await scene.needs_a_look() == 1

    await scene.lina_enrolls()

    assert await scene.needs_a_look() == 0
    assert await scene.publish(photo) is None
    assert await scene.sees(scene.lina, photo)
    assert not await scene.sees(scene.other, photo)


async def test_a_published_photo_stops_being_public_once_someone_is_recognised(
    scene: Scene,
) -> None:
    photo = await scene.doubtful_photo()
    assert await scene.publish(photo) == photo
    assert await scene.sees(scene.other, photo)

    await scene.lina_enrolls()
    assert await scene.sees(scene.lina, photo)
    assert not await scene.sees(scene.other, photo)

    # Not public again when the account, and its match, are gone.
    await scene.conn.execute(
        text("DELETE FROM users WHERE id = :u"), {"u": scene.lina}
    )
    assert not await scene.sees(scene.other, photo)


async def test_a_group_photo_waits_for_the_recognised_member(scene: Scene) -> None:
    photo = await scene.doubtful_photo(faces=2)
    assert await scene.publish(photo) == photo

    await scene.lina_enrolls()
    assert not await scene.sees(scene.other, photo)

    # The worker getting the same photo again must not skip the approval.
    await scene.photos.mark_photo_low_confidence_private(id=photo)
    found = await scene.photos.get_photo_by_id(id=photo)
    assert found is not None
    assert str(getattr(found.status, "value", found.status)) == "pending"
    assert await scene.needs_a_look() == 0


async def test_a_staff_decision_survives_a_second_processing(scene: Scene) -> None:
    photo = await scene.doubtful_photo()
    await scene.publish(photo)
    await scene.photos.mark_photo_low_confidence_private(id=photo)
    assert await scene.sees(scene.other, photo)


async def test_the_event_count_includes_published_photos(scene: Scene) -> None:
    await scene.publish(await scene.doubtful_photo())
    (event,) = [
        e
        async for e in participant_queries.AsyncQuerier(scene.conn).get_user_events(
            user_id=scene.other
        )
    ]
    assert event.photo_count == 1
