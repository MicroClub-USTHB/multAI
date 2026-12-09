"""Members are only recognised in the events they joined, and only see the
photos they are on. Runs the matching queries on a real Postgres (pgvector),
in a transaction that is rolled back."""

import uuid

import pytest
from sqlalchemy import text

from db.generated import photo_faces as photo_face_queries
from db.generated import photos as photo_queries
from db.generated import user as user_queries

pytestmark = pytest.mark.integration

THRESHOLD = 0.5


def _vec(axis: int, tilt: int | None = None) -> str:
    """Faces on the same axis are the same person; a tilt moves the vector a
    little off its axis, still well within the threshold."""
    values = ["0"] * 512
    values[axis] = "1"
    if tilt is not None:
        values[tilt] = "0.2"
    return "[" + ",".join(values) + "]"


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


async def _event(conn) -> uuid.UUID:
    return (
        await conn.execute(
            text(
                "INSERT INTO events (name, event_code, event_date) "
                "VALUES ('test', :code, NOW()) RETURNING id"
            ),
            {"code": uuid.uuid4().hex},
        )
    ).scalar_one()


async def _member(
    conn, axis: int, *events: uuid.UUID, tilt: int | None = None
) -> uuid.UUID:
    user_id = (
        await conn.execute(
            text(
                "INSERT INTO users (email, face_embedding) "
                "VALUES (:email, CAST(:emb AS vector)) RETURNING id"
            ),
            {"email": f"{uuid.uuid4().hex}@test.local", "emb": _vec(axis, tilt)},
        )
    ).scalar_one()
    for event_id in events:
        await _join(conn, user_id, event_id)
    return user_id


async def _join(conn, user_id: uuid.UUID, event_id: uuid.UUID) -> None:
    await conn.execute(
        text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
        {"e": event_id, "u": user_id},
    )


async def _photo(
    conn, event_id: uuid.UUID, *faces: int, visibility: str = "private"
) -> uuid.UUID:
    photo_id = (
        await conn.execute(
            text(
                "INSERT INTO photos (event_id, storage_key, status, visibility) "
                "VALUES (:e, :k, 'approved', :v) RETURNING id"
            ),
            {"e": event_id, "k": uuid.uuid4().hex, "v": visibility},
        )
    ).scalar_one()
    for index, axis in enumerate(faces):
        await conn.execute(
            text(
                "INSERT INTO photo_faces (photo_id, face_index, embedding) "
                "VALUES (:p, :i, CAST(:emb AS vector))"
            ),
            {"p": photo_id, "i": index, "emb": _vec(axis)},
        )
    return photo_id


async def _past_photos(conn, user_id, event_id=None) -> set[uuid.UUID]:
    faces = photo_face_queries.AsyncQuerier(conn)
    await faces.widen_face_search()
    return {
        row.photo_id
        async for row in faces.find_past_faces_for_user(
            user_id=user_id,
            event_id=event_id,
            max_distance=THRESHOLD,
            max_faces=100,
        )
    }


async def test_a_new_photo_is_only_matched_to_participants(conn) -> None:
    joined, other = await _event(conn), await _event(conn)
    sara = await _member(conn, 1, joined)
    await _member(conn, 2, other)  # Karim did not join this event
    photo = await _photo(conn, joined)
    users = user_queries.AsyncQuerier(conn)

    sara_face = await users.find_closest_participant_by_embedding(
        embedding=_vec(1), photo_id=photo
    )
    karim_face = await users.find_closest_participant_by_embedding(
        embedding=_vec(2), photo_id=photo
    )

    assert sara_face is not None
    assert sara_face.id == sara and sara_face.distance < THRESHOLD
    # Karim's face is not given to him: the closest participant is far away.
    assert karim_face is not None and karim_face.distance > THRESHOLD


async def test_a_group_photo_only_asks_participants(conn) -> None:
    joined, other = await _event(conn), await _event(conn)
    sara = await _member(conn, 1, joined)
    await _member(conn, 2, other)
    photo = await _photo(conn, joined)
    faces = photo_face_queries.AsyncQuerier(conn)

    approvals = [
        await faces.insert_photo_face_with_approval(
            photo_face_queries.InsertPhotoFaceWithApprovalParams(
                photo_id=photo,
                face_index=index,
                column_3=_vec(axis),
                face_embedding=THRESHOLD,
                bbox=None,
                decision="pending",
            )
        )
        for index, axis in enumerate([1, 2])
    ]

    assert approvals[0] is not None and approvals[0].user_id == sara
    assert approvals[1] is None  # Karim did not join
    stored = await conn.execute(
        text("SELECT COUNT(*) FROM photo_faces WHERE photo_id = :p"), {"p": photo}
    )
    assert stored.scalar_one() == 2  # both faces are kept for later


async def test_past_photos_come_from_the_events_joined(conn) -> None:
    first, second = await _event(conn), await _event(conn)
    sara = await _member(conn, 1, first)
    in_first = await _photo(conn, first, 1)
    in_second = await _photo(conn, second, 1)

    assert await _past_photos(conn, sara) == {in_first}

    await _join(conn, sara, second)
    assert await _past_photos(conn, sara, event_id=second) == {in_second}
    assert await _past_photos(conn, sara) == {in_first, in_second}


async def test_a_look_alike_outside_the_event_does_not_take_the_face(conn) -> None:
    joined, other = await _event(conn), await _event(conn)
    sara = await _member(conn, 1, joined, tilt=3)
    # Looks even more like the face, but did not join Sara's event.
    await _member(conn, 1, other)
    photo = await _photo(conn, joined, 1)

    assert await _past_photos(conn, sara) == {photo}


async def _gallery(conn, user_id, event_id) -> tuple[set[uuid.UUID], int]:
    photos = photo_queries.AsyncQuerier(conn)
    listed = {
        photo.id
        async for photo in photos.list_event_photos_for_user(
            photo_queries.ListEventPhotosForUserParams(
                user_id=user_id, event_id=event_id, column_3="desc", limit=50, offset=0
            )
        )
    }
    count = await photos.count_event_photos_for_user(user_id=user_id, event_id=event_id)
    return listed, count or 0


async def test_participants_see_their_photos_and_the_event_ones(conn) -> None:
    event = await _event(conn)
    sara = await _member(conn, 1, event)
    stranger = await _member(conn, 2)  # did not join
    # Public face-bearing photos are hidden unless staff review them explicitly.
    other_person = await _photo(conn, event, 5, visibility="public")
    venue = await _photo(conn, event, visibility="public")  # nobody on it
    sara_alone = await _photo(conn, event, 1)
    reviewed_low_confidence = await _photo(conn, event, 2, visibility="public")
    await conn.execute(
        text(
            "UPDATE photos SET low_confidence_faces = true, "
            "low_confidence_reviewed_at = NOW() WHERE id = :p"
        ),
        {"p": reviewed_low_confidence},
    )
    await conn.execute(
        text(
            "INSERT INTO face_matches (photo_face_id, user_id, confidence) "
            "SELECT id, :u, 0.1 FROM photo_faces WHERE photo_id = :p"
        ),
        {"u": sara, "p": sara_alone},
    )
    photos = photo_queries.AsyncQuerier(conn)

    assert await _gallery(conn, sara, event) == (
        {venue, sara_alone, reviewed_low_confidence},
        3,
    )
    assert await _gallery(conn, stranger, event) == (set(), 0)
    assert await photos.is_event_photo_for_member(user_id=sara, photo_id=venue)
    assert not await photos.is_event_photo_for_member(user_id=stranger, photo_id=venue)
    assert not await photos.is_event_photo_for_member(
        user_id=sara, photo_id=other_person
    )
    assert await photos.is_event_photo_for_member(
        user_id=sara, photo_id=reviewed_low_confidence
    )
    assert not await photos.is_event_photo_for_member(
        user_id=stranger, photo_id=reviewed_low_confidence
    )
