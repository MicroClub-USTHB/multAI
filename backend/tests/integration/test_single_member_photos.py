"""A group photo where a single member is recognised, as its main face and
clearly, goes straight to them: on analysis (the queries the photo worker
uses), when they join after the analysis, when a "not me" hands the photo to
them, and for photos analysed before the rule (the one-off script).

Real PostgreSQL (pgvector); notifications are mocked. Everything runs in one
transaction that is rolled back.
"""

import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import settings
from app.infra.database import _register_jsonb_codec
from app.service.not_me import NotMeService
from app.service.past_photo_match import PastPhotoMatches, PastPhotoMatchService
from app.service.photo_approval import PhotoApprovalService
from app.tasks.promote_single_member_photos import promote
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_not_me_reports as report_queries
from db.generated import photo_reviews as review_queries
from db.generated import photos as photo_queries

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

BIG, SMALL = 400, 60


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

    async def photo(
        self, *faces: tuple[int, int], status: str = "pending"
    ) -> uuid.UUID:
        """faces: (axis, width in pixels) of each face."""
        photo_id = (
            await self.conn.execute(
                text(
                    "INSERT INTO photos (event_id, storage_key, status) "
                    "VALUES (:e, :k, :s) RETURNING id"
                ),
                {"e": self.event_id, "k": uuid.uuid4().hex, "s": status},
            )
        ).scalar_one()
        for index, (axis, size) in enumerate(faces):
            x = index * 1000
            await self.conn.execute(
                text(
                    "INSERT INTO photo_faces (photo_id, face_index, embedding, bbox) "
                    "VALUES (:p, :i, CAST(:emb AS vector), :b)"
                ),
                {
                    "p": photo_id,
                    "i": index,
                    "emb": _vec(axis),
                    "b": json.dumps({"x1": x, "y1": 0, "x2": x + size, "y2": size}),
                },
            )
        return photo_id

    async def face_ids(self, photo_id: uuid.UUID) -> list[uuid.UUID]:
        rows = await self.conn.execute(
            text("SELECT id FROM photo_faces WHERE photo_id = :p ORDER BY face_index"),
            {"p": photo_id},
        )
        return [r[0] for r in rows]

    async def ask(self, photo_id: uuid.UUID, *user_ids: uuid.UUID) -> None:
        for user_id in user_ids:
            await approval_queries.AsyncQuerier(self.conn).create_photo_approval(
                photo_id=photo_id, user_id=user_id, decision="pending"
            )

    async def approvals(self, photo_id: uuid.UUID) -> dict[uuid.UUID, str]:
        return {
            a.user_id: a.decision
            async for a in approval_queries.AsyncQuerier(
                self.conn
            ).get_photo_approvals_by_photo_id(photo_id=photo_id)
        }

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

    def past(self) -> PastPhotoMatchService:
        return PastPhotoMatchService(
            photo_face_querier=photo_face_queries.AsyncQuerier(self.conn),
            photo_approval_querier=approval_queries.AsyncQuerier(self.conn),
            photo_querier=photo_queries.AsyncQuerier(self.conn),
            photo_review_querier=review_queries.AsyncQuerier(self.conn),
            notification_service=self.notifications,
        )

    def not_me(self) -> NotMeService:
        conn = self.conn
        return NotMeService(
            conn=conn,
            report_querier=report_queries.AsyncQuerier(conn),
            photo_querier=photo_queries.AsyncQuerier(conn),
            photo_face_querier=photo_face_queries.AsyncQuerier(conn),
            photo_approval_querier=approval_queries.AsyncQuerier(conn),
            photo_review_querier=review_queries.AsyncQuerier(conn),
            photo_approval_service=PhotoApprovalService(
                photo_approval_querier=approval_queries.AsyncQuerier(conn),
                photo_querier=photo_queries.AsyncQuerier(conn),
                photo_face_querier=photo_face_queries.AsyncQuerier(conn),
                photo_review_querier=review_queries.AsyncQuerier(conn),
                storage_service=AsyncMock(),
                variant_service=AsyncMock(),
                notification_service=self.notifications,
            ),
            notification_service=self.notifications,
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
                    "VALUES ('Conference', :code, NOW()) RETURNING id"
                ),
                {"code": uuid.uuid4().hex},
            )
        ).scalar_one()
        yield Scene(conn=conn, notifications=AsyncMock(), event_id=event_id)
        await conn.rollback()
    await engine.dispose()


# --- the queries of the photo worker ----------------------------------------


async def test_a_face_is_stored_with_the_member_it_looks_most_like(
    scene: Scene,
) -> None:
    sara = await scene.member(1)
    await scene.member(1, tilt=2)  # looks like her, a little less
    photo = await scene.photo()
    faces = photo_face_queries.AsyncQuerier(scene.conn)

    row = await faces.insert_photo_face_find_member(
        photo_face_queries.InsertPhotoFaceFindMemberParams(
            photo_id=photo,
            face_index=0,
            embedding=_vec(1),
            bbox='{"x1": 0, "y1": 0, "x2": 10, "y2": 10}',
            max_distance=0.5,
        )
    )
    stranger = await faces.insert_photo_face_find_member(
        photo_face_queries.InsertPhotoFaceFindMemberParams(
            photo_id=photo, face_index=1, embedding=_vec(9), bbox=None, max_distance=0.5
        )
    )

    assert row is not None and row.user_id == sara and row.distance < 0.001
    assert row.photo_face_id == (await scene.face_ids(photo))[0]
    # A stranger's face is stored too, with nobody.
    assert stranger is not None and stranger.user_id is None
    assert len(await scene.face_ids(photo)) == 2
    # Nobody is linked to the photo yet: the worker decides.
    assert await scene.approvals(photo) == {}


async def test_members_on_a_photo_are_those_asked_or_matched(scene: Scene) -> None:
    sara, ali, nadia = (
        await scene.member(1),
        await scene.member(2),
        await scene.member(3),
    )
    photo = await scene.photo((1, BIG), (2, BIG), (3, BIG))
    await scene.ask(photo, sara)
    faces = photo_face_queries.AsyncQuerier(scene.conn)
    await faces.create_face_match(
        photo_face_id=(await scene.face_ids(photo))[1], user_id=ali, confidence=0.1
    )

    on_photo = {u async for u in faces.list_members_on_photo(photo_id=photo)}

    assert on_photo == {sara, ali}
    assert nadia not in on_photo


# --- joining after the analysis ---------------------------------------------


async def test_joining_gives_the_photos_where_the_member_is_in_front(
    scene: Scene,
) -> None:
    sara = await scene.member(1)
    in_front = await scene.photo((1, BIG), (9, SMALL), (8, SMALL))
    behind = await scene.photo((9, BIG), (1, SMALL))

    result = await scene.past().match_user(sara)

    assert result == PastPhotoMatches(own_photos=1, group_photos=1)
    assert await scene.gallery(sara) == {in_front}
    assert await scene.status(in_front) == "approved"
    assert await scene.approvals(in_front) == {}
    assert await scene.approvals(behind) == {sara: "pending"}
    assert await scene.status(behind) == "pending"


async def test_joining_a_photo_someone_already_has_asks(scene: Scene) -> None:
    sara, ali = await scene.member(1), await scene.member(2)
    photo = await scene.photo((1, BIG), (2, SMALL), status="approved")
    await scene.ask(photo, ali)

    result = await scene.past().match_user(sara)

    assert result == PastPhotoMatches(own_photos=0, group_photos=1)
    assert await scene.approvals(photo) == {ali: "pending", sara: "pending"}


# --- "not me" ---------------------------------------------------------------


async def test_not_me_hands_the_photo_to_the_member_in_front(scene: Scene) -> None:
    ali = await scene.member(1, tilt=2)  # matched by mistake
    sara = await scene.member(1)
    photo = await scene.photo((1, BIG), (9, SMALL), status="approved")
    await photo_face_queries.AsyncQuerier(scene.conn).create_face_match(
        photo_face_id=(await scene.face_ids(photo))[0], user_id=ali, confidence=0.02
    )

    result = await scene.not_me().report(user_id=ali, photo_id=photo)

    assert result.reassigned == 1
    assert await scene.gallery(sara) == {photo}
    assert await scene.gallery(ali) == set()
    assert await scene.approvals(photo) == {}
    assert await scene.status(photo) == "approved"


async def test_not_me_asks_a_member_in_the_background(scene: Scene) -> None:
    ali = await scene.member(1, tilt=2)
    sara = await scene.member(1)
    photo = await scene.photo((9, BIG), (1, SMALL), status="pending")
    await scene.ask(photo, ali)

    await scene.not_me().report(user_id=ali, photo_id=photo)

    assert await scene.approvals(photo) == {sara: "pending"}
    assert await scene.gallery(sara) == set()


# --- photos analysed before the rule ----------------------------------------


async def test_the_script_gives_waiting_photos_to_their_member(scene: Scene) -> None:
    sara, ali = await scene.member(1), await scene.member(2)
    in_front = await scene.photo((1, BIG), (9, SMALL))
    behind = await scene.photo((9, BIG), (1, SMALL))
    two_members = await scene.photo((1, BIG), (2, BIG))
    decided = await scene.photo((1, BIG), (9, SMALL), status="approved")
    for photo in (in_front, behind):
        await scene.ask(photo, sara)
    await scene.ask(two_members, sara, ali)
    await scene.ask(decided, sara)
    await approval_queries.AsyncQuerier(scene.conn).update_photo_approval_decision(
        photo_id=decided, decision="approved", user_id=sara
    )

    dry = await promote(scene.conn, apply=False)

    assert (dry.promoted, dry.members) == (1, {sara: 1})
    assert await scene.approvals(in_front) == {sara: "pending"}
    assert await scene.gallery(sara) == {decided}

    done = await promote(scene.conn, apply=True)

    assert (done.promoted, done.members) == (1, {sara: 1})
    assert await scene.gallery(sara) == {in_front, decided}
    assert await scene.status(in_front) == "approved"
    assert await scene.approvals(in_front) == {}
    assert await scene.approvals(behind) == {sara: "pending"}
    assert await scene.approvals(two_members) == {sara: "pending", ali: "pending"}
    assert await scene.approvals(decided) == {sara: "approved"}
    notes = (
        await scene.conn.execute(
            text("SELECT type, payload FROM notifications WHERE user_id = :u"),
            {"u": sara},
        )
    ).all()
    assert [(t, p["count"]) for t, p in notes] == [("face_match", 1)]

    again = await promote(scene.conn, apply=True)

    assert again.promoted == 0
