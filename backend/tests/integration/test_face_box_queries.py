"""The face box queries on a real Postgres (pgvector), in a transaction that is
rolled back."""

import json
import uuid

import pytest
from sqlalchemy import text

from db.generated import photo_faces as photo_face_queries

pytestmark = pytest.mark.integration

PIXELS = '{"x1": 1.0, "y1": 2.0, "x2": 3.0, "y2": 4.0}'


def _vec(axis: int) -> str:
    values = ["0"] * 512
    values[axis] = "1"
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


async def _insert(conn, statement: str, **params: object) -> uuid.UUID:
    return (await conn.execute(text(statement), params)).scalar_one()


async def _member(conn, axis: int) -> uuid.UUID:
    return await _insert(
        conn,
        "INSERT INTO users (email, face_embedding) "
        "VALUES (:email, CAST(:emb AS vector)) RETURNING id",
        email=f"{uuid.uuid4().hex}@test.local",
        emb=_vec(axis),
    )


async def _photo(conn, *faces: tuple[int, str | None]) -> uuid.UUID:
    """A photo with one face per (axis, bbox), stored last index first so the
    queries have to order them."""
    event_id = await _insert(
        conn,
        "INSERT INTO events (name, event_code, event_date) "
        "VALUES ('test', :code, NOW()) RETURNING id",
        code=uuid.uuid4().hex,
    )
    photo_id = await _insert(
        conn,
        "INSERT INTO photos (event_id, storage_key, status, visibility) "
        "VALUES (:e, :k, 'approved', 'private') RETURNING id",
        e=event_id,
        k=uuid.uuid4().hex,
    )
    for index, (axis, bbox) in reversed(list(enumerate(faces))):
        await conn.execute(
            text(
                "INSERT INTO photo_faces (photo_id, face_index, embedding, bbox) "
                "VALUES (:p, :i, CAST(:emb AS vector), :bbox)"
            ),
            {"p": photo_id, "i": index, "emb": _vec(axis), "bbox": bbox},
        )
    return photo_id


async def _face_id(conn, photo_id: uuid.UUID, index: int) -> uuid.UUID:
    return await _insert(
        conn,
        "SELECT id FROM photo_faces WHERE photo_id = :p AND face_index = :i",
        p=photo_id,
        i=index,
    )


async def test_member_boxes_report_the_link_the_approval_and_the_distance(
    conn,
) -> None:
    sara = await _member(conn, 1)
    solo = await _photo(conn, (2, "first"), (1, "second"))
    group = await _photo(conn, (1, "third"), (2, "fourth"))
    unasked = await _photo(conn, (2, "other"))
    await conn.execute(
        text(
            "INSERT INTO face_matches (photo_face_id, user_id, confidence) "
            "VALUES (:f, :u, 0)"
        ),
        {"f": await _face_id(conn, solo, 1), "u": sara},
    )
    await conn.execute(
        text(
            "INSERT INTO photo_approvals (photo_id, user_id, decision) "
            "VALUES (:p, :u, 'pending')"
        ),
        {"p": group, "u": sara},
    )

    rows = [
        row
        async for row in photo_face_queries.AsyncQuerier(
            conn
        ).list_face_boxes_for_member(user_id=sara, photo_ids=[solo, group])
    ]

    assert unasked not in {row.photo_id for row in rows}
    by_photo = {
        photo: [r for r in rows if r.photo_id == photo] for photo in (solo, group)
    }
    assert [r.bbox for r in by_photo[solo]] == ["first", "second"]
    assert [r.is_linked for r in by_photo[solo]] == [False, True]
    assert [r.was_asked for r in by_photo[solo]] == [False, False]
    assert [r.is_linked for r in by_photo[group]] == [False, False]
    assert [r.was_asked for r in by_photo[group]] == [True, True]
    assert [round(r.distance, 3) for r in by_photo[group]] == [0.0, 1.0]


async def test_staff_boxes_come_in_face_order(conn) -> None:
    photo = await _photo(conn, (1, "first"), (2, "second"))
    await _photo(conn, (1, "other"))

    rows = [
        row
        async for row in photo_face_queries.AsyncQuerier(
            conn
        ).list_face_boxes_for_photos(photo_ids=[photo])
    ]

    assert [r.bbox for r in rows] == ["first", "second"]


async def test_the_image_size_is_added_once_to_boxes_without_it(conn) -> None:
    faces = photo_face_queries.AsyncQuerier(conn)
    photo = await _photo(conn, (1, PIXELS), (2, None))

    async def missing() -> set[uuid.UUID]:
        return {photo_id async for photo_id in faces.list_photos_missing_face_image_size()}

    assert photo in await missing()
    await faces.set_face_image_size(photo_id=photo, image_width=300, image_height=200)

    assert photo not in await missing()
    stored = [
        row.bbox async for row in faces.list_face_boxes_for_photos(photo_ids=[photo])
    ]
    assert stored[1] is None
    assert json.loads(stored[0]) == {
        **json.loads(PIXELS),
        "image_width": 300,
        "image_height": 200,
    }
