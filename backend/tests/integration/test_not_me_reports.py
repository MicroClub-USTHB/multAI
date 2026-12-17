"""A member says "this is not me": the photo leaves their gallery only, is never
given to them again, and goes to whoever of the event looks most like the face.

Real PostgreSQL (pgvector); notifications and storage are mocked. Everything
runs in one transaction that is rolled back.
"""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest
from fastapi.exceptions import HTTPException
from sqlalchemy import event as sa_event
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.infra.database import _register_jsonb_codec
from app.service.not_me import NotMeService
from app.service.photo_approval import PhotoApprovalService
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_not_me_reports as report_queries
from db.generated import photo_reviews as review_queries
from db.generated import photos as photo_queries
from db.generated import user as user_queries
from db.generated import user_collections as collection_queries

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

THRESHOLD = 0.5


def _vec(axis: int, tilt: int | None = None) -> str:
    """Faces on the same axis are the same person; a tilt moves the vector a
    little off its axis (cosine distance about 0.02), still a match."""
    values = ["0"] * 512
    values[axis] = "1"
    if tilt is not None:
        values[tilt] = "0.2"
    return "[" + ",".join(values) + "]"


@dataclass
class Scene:
    conn: AsyncConnection
    service: NotMeService
    approvals: PhotoApprovalService
    notifications: AsyncMock
    event_id: uuid.UUID

    async def member(self, axis: int, tilt: int | None = None) -> uuid.UUID:
        user_id = (
            await self.conn.execute(
                text(
                    "INSERT INTO users (email, face_embedding) "
                    "VALUES (:email, CAST(:emb AS vector)) RETURNING id"
                ),
                {"email": f"{uuid.uuid4().hex}@test.local", "emb": _vec(axis, tilt)},
            )
        ).scalar_one()
        await self.conn.execute(
            text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
            {"e": self.event_id, "u": user_id},
        )
        return user_id

    async def photo(self, *faces: int, status: str = "approved") -> uuid.UUID:
        photo_id = (
            await self.conn.execute(
                text(
                    "INSERT INTO photos (event_id, storage_key, status) "
                    "VALUES (:e, :k, :s) RETURNING id"
                ),
                {"e": self.event_id, "k": uuid.uuid4().hex, "s": status},
            )
        ).scalar_one()
        for index, axis in enumerate(faces):
            await self.conn.execute(
                text(
                    "INSERT INTO photo_faces (photo_id, face_index, embedding) "
                    "VALUES (:p, :i, CAST(:emb AS vector))"
                ),
                {"p": photo_id, "i": index, "emb": _vec(axis)},
            )
        return photo_id

    async def match(self, photo_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """What the photo worker does for a photo of one face."""
        face_id = (
            await self.conn.execute(
                text("SELECT id FROM photo_faces WHERE photo_id = :p"), {"p": photo_id}
            )
        ).scalar_one()
        await photo_face_queries.AsyncQuerier(self.conn).create_face_match(
            photo_face_id=face_id, user_id=user_id, confidence=0.1
        )

    async def ask(self, photo_id: uuid.UUID, *user_ids: uuid.UUID) -> None:
        """What the photo worker does for a group photo."""
        for user_id in user_ids:
            await approval_queries.AsyncQuerier(self.conn).create_photo_approval(
                photo_id=photo_id, user_id=user_id, decision="pending"
            )

    async def status(self, photo_id: uuid.UUID) -> str:
        photo = await photo_queries.AsyncQuerier(self.conn).get_photo_by_id(id=photo_id)
        assert photo is not None
        return str(getattr(photo.status, "value", photo.status))

    async def gallery(self, user_id: uuid.UUID) -> set[uuid.UUID]:
        return {
            p.id
            async for p in photo_queries.AsyncQuerier(self.conn).list_user_photos(
                photo_queries.ListUserPhotosParams(
                    user_id=user_id,
                    column_2=None,  # type: ignore[arg-type]
                    column_3="desc",
                    limit=50,
                    offset=0,
                )
            )
        }

    async def past_photos(self, user_id: uuid.UUID) -> set[uuid.UUID]:
        faces = photo_face_queries.AsyncQuerier(self.conn)
        await faces.widen_face_search()
        return {
            row.photo_id
            async for row in faces.find_past_faces_for_user(
                user_id=user_id,
                event_id=None,
                max_distance=THRESHOLD,
                max_faces=100,
            )
        }

    def notified(self, user_id: uuid.UUID) -> list[str]:
        return [
            call.kwargs["type"]
            for call in self.notifications.create_notification.await_args_list
            if call.kwargs["user_id"] == user_id
        ]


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
                    "VALUES ('Open Days', :code, NOW()) RETURNING id"
                ),
                {"code": uuid.uuid4().hex},
            )
        ).scalar_one()
        notifications = AsyncMock()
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
            service=NotMeService(
                conn=conn,
                report_querier=report_queries.AsyncQuerier(conn),
                photo_querier=photo_queries.AsyncQuerier(conn),
                photo_face_querier=photo_face_queries.AsyncQuerier(conn),
                photo_approval_querier=approval_queries.AsyncQuerier(conn),
                photo_review_querier=review_queries.AsyncQuerier(conn),
                photo_approval_service=approvals,
                notification_service=notifications,
            ),
            approvals=approvals,
            notifications=notifications,
            event_id=event_id,
        )
        await conn.rollback()
    await engine.dispose()


async def test_a_photo_of_someone_else_leaves_the_gallery(scene: Scene) -> None:
    sara = await scene.member(1)
    photo = await scene.photo(1)
    await scene.match(photo, sara)
    assert await scene.gallery(sara) == {photo}

    result = await scene.service.report(user_id=sara, photo_id=photo)

    assert result.kind == "own"
    assert await scene.gallery(sara) == set()
    (report,) = [
        r
        async for r in report_queries.AsyncQuerier(scene.conn).list_not_me_reports(
            limit_count=100, offset_count=0
        )
        if r.photo_id == photo
    ]
    assert (report.photo_id, report.user_id, report.kind) == (photo, sara, "own")
    assert report.event_name == "Open Days"
    # How close the refused match was, for tuning the threshold (#111).
    assert report.distance == pytest.approx(0.0, abs=1e-6)


async def test_it_leaves_their_favorites_and_albums(scene: Scene) -> None:
    sara = await scene.member(1)
    photo = await scene.photo(1)
    await scene.match(photo, sara)
    collections = collection_queries.AsyncQuerier(scene.conn)
    await collections.add_favorite_photo(user_id=sara, photo_id=photo)
    album = await collections.create_album(user_id=sara, name="Summer")
    assert album is not None
    await collections.add_album_photo(album_id=album.id, photo_id=photo)

    await scene.service.report(user_id=sara, photo_id=photo)

    favorites = [
        f
        async for f in collections.favorite_photo_ids_among(
            user_id=sara, photo_ids=[photo]
        )
    ]
    in_album = (
        await scene.conn.execute(
            text("SELECT COUNT(*) FROM user_album_photos WHERE album_id = :a"),
            {"a": album.id},
        )
    ).scalar_one()
    assert favorites == [] and in_album == 0


async def test_the_face_goes_to_the_member_who_looks_most_like_it_next(
    scene: Scene,
) -> None:
    sara = await scene.member(1)
    karim = await scene.member(1, tilt=3)  # a close look-alike
    photo = await scene.photo(1)
    await scene.match(photo, sara)

    await scene.service.report(user_id=sara, photo_id=photo)

    assert await scene.gallery(karim) == {photo}
    assert await scene.status(photo) == "approved"
    assert scene.notified(karim) == ["face_match"]
    assert scene.notified(sara) == []


async def test_nobody_close_enough_leaves_the_face_to_nobody(scene: Scene) -> None:
    sara = await scene.member(1)
    omar = await scene.member(2)  # looks nothing like the face
    photo = await scene.photo(1)
    await scene.match(photo, sara)

    await scene.service.report(user_id=sara, photo_id=photo)

    assert await scene.gallery(omar) == set()
    assert scene.notifications.create_notification.await_count == 0


async def test_the_others_keep_a_group_photo(scene: Scene) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    photo = await scene.photo(1, 2, status="pending")
    await scene.ask(photo, sara, omar)
    await scene.approvals.decide(photo_id=photo, user_id=omar, decision="approved")
    assert await scene.status(photo) == "pending"  # waiting for Sara

    result = await scene.service.report(user_id=sara, photo_id=photo)

    assert result.kind == "group"
    # Omar already said yes and nobody else is waited for: it goes out.
    assert await scene.status(photo) == "approved"
    assert await scene.gallery(omar) == {photo}
    assert await scene.gallery(sara) == set()
    assert scene.notified(omar) == ["photo_fully_approved"]


async def test_a_group_photo_still_waits_for_the_others(scene: Scene) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    photo = await scene.photo(1, 2, status="pending")
    await scene.ask(photo, sara, omar)

    await scene.service.report(user_id=sara, photo_id=photo)

    assert await scene.status(photo) == "pending"
    remaining = [
        a.user_id
        async for a in approval_queries.AsyncQuerier(
            scene.conn
        ).get_photo_approvals_by_photo_id(photo_id=photo)
    ]
    assert remaining == [omar]


async def test_saying_not_me_withdraws_a_removal_request(scene: Scene) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    photo = await scene.photo(1, 2, status="pending")
    await scene.ask(photo, sara, omar)
    await scene.approvals.decide(
        photo_id=photo, user_id=sara, decision="rejected", reason="looks"
    )
    _, open_reviews = await scene.approvals.list_reviews(
        status="pending", limit=10, offset=0
    )
    assert [r.photo_id for r in open_reviews] == [photo]

    await scene.service.report(user_id=sara, photo_id=photo)

    _, open_reviews = await scene.approvals.list_reviews(
        status="pending", limit=10, offset=0
    )
    assert open_reviews == []
    assert await scene.status(photo) == "pending"  # still waiting for Omar


async def test_a_group_photo_asks_the_next_look_alike(scene: Scene) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    karim = await scene.member(1, tilt=3)
    photo = await scene.photo(1, 2, status="pending")
    await scene.ask(photo, sara, omar)

    await scene.service.report(user_id=sara, photo_id=photo)

    asked = {
        a.user_id
        async for a in approval_queries.AsyncQuerier(
            scene.conn
        ).get_photo_approvals_by_photo_id(photo_id=photo)
    }
    assert asked == {omar, karim}
    assert scene.notified(karim) == ["photo_approval"]
    # Omar was already asked: he is not asked twice for his own face.
    assert scene.notified(omar) == []


async def test_a_group_photo_waits_for_the_look_alike_before_going_out(
    scene: Scene,
) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    karim = await scene.member(1, tilt=3)
    photo = await scene.photo(1, 2, status="pending")
    await scene.ask(photo, sara, omar)
    await scene.approvals.decide(photo_id=photo, user_id=omar, decision="approved")

    await scene.service.report(user_id=sara, photo_id=photo)

    # Karim is asked now, so the photo is not out yet, and Omar is not told
    # it is.
    assert await scene.status(photo) == "pending"
    assert scene.notified(karim) == ["photo_approval"]
    assert scene.notified(omar) == []


async def test_a_photo_not_given_to_the_member_cannot_be_reported(
    scene: Scene,
) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    photo = await scene.photo(1)
    await scene.match(photo, sara)

    with pytest.raises(HTTPException) as raised:
        await scene.service.report(user_id=omar, photo_id=photo)
    assert raised.value.status_code == 404
    assert await scene.gallery(sara) == {photo}


async def test_the_member_is_never_matched_to_the_photo_again(scene: Scene) -> None:
    sara = await scene.member(1)
    own = await scene.photo(1)
    await scene.match(own, sara)
    group = await scene.photo(1, 2, status="pending")
    await scene.ask(group, sara)

    await scene.service.report(user_id=sara, photo_id=own)
    await scene.service.report(user_id=sara, photo_id=group)

    # A new selfie or joining again looks at the stored faces: not these.
    assert await scene.past_photos(sara) == set()
    # Analysing the photos again (a second look) does not give them back.
    closest = await user_queries.AsyncQuerier(
        scene.conn
    ).find_closest_participant_by_embedding(embedding=_vec(1), photo_id=own)
    assert closest is None or closest.id != sara
    again = await photo_face_queries.AsyncQuerier(
        scene.conn
    ).insert_photo_face_with_approval(
        photo_face_queries.InsertPhotoFaceWithApprovalParams(
            photo_id=group,
            face_index=0,
            column_3=_vec(1),
            face_embedding=THRESHOLD,
            bbox=None,
            decision="pending",
        )
    )
    assert again is None


async def test_a_member_who_said_not_me_does_not_hide_the_face_from_another(
    scene: Scene,
) -> None:
    sara = await scene.member(1)
    photo = await scene.photo(1)
    await scene.match(photo, sara)
    await scene.service.report(user_id=sara, photo_id=photo)

    # Karim enrols afterwards. Sara looks more like the face than he does,
    # but she said it is not her, so it is his to find.
    karim = await scene.member(1, tilt=3)
    assert await scene.past_photos(karim) == {photo}


async def test_linked_photos_are_the_ones_the_matching_gave(scene: Scene) -> None:
    sara, omar = await scene.member(1), await scene.member(2)
    own = await scene.photo(1)
    await scene.match(own, sara)
    group = await scene.photo(1, 2, status="pending")
    await scene.ask(group, sara)
    nobody = await scene.photo()

    linked = await scene.service.linked_photo_ids(
        user_id=sara, photo_ids=[own, group, nobody]
    )

    assert linked == {own, group}
    assert await scene.service.linked_photo_ids(user_id=omar, photo_ids=[own]) == set()
