"""A low-confidence photo staff published must appear in the member's main
gallery (GET /user/photos), not just in the event gallery. On real Postgres,
in a transaction that is rolled back."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from db.generated import photos as photo_queries

pytestmark = pytest.mark.integration


@pytest.fixture
async def conn():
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


async def _insert_user(conn, email: str):
    return (
        await conn.execute(
            text("INSERT INTO users (email) VALUES (:email) RETURNING id"),
            {"email": email},
        )
    ).scalar_one()


async def _insert_event(conn):
    return (
        await conn.execute(
            text(
                "INSERT INTO events (name, event_code, event_date) "
                "VALUES ('test', :code, NOW()) RETURNING id"
            ),
            {"code": uuid.uuid4().hex},
        )
    ).scalar_one()


async def _insert_photo(
    conn,
    event_id,
    *,
    visibility: str,
    reviewed: bool,
):
    photo_id = (
        await conn.execute(
            text(
                "INSERT INTO photos (event_id, storage_key, visibility, status, "
                "low_confidence_faces, low_confidence_reviewed_at) "
                "VALUES (:e, :k, :v, 'approved', true, "
                "CASE WHEN CAST(:r AS boolean) THEN NOW() ELSE NULL END) RETURNING id"
            ),
            {
                "e": event_id,
                "k": uuid.uuid4().hex,
                "v": visibility,
                "r": reviewed,
            },
        )
    ).scalar_one()
    # A face row keeps these out of the "nobody on the photo" path; only the
    # low-confidence review rule should decide visibility here.
    await conn.execute(
        text("INSERT INTO photo_faces (photo_id, face_index) VALUES (:p, 0)"),
        {"p": photo_id},
    )
    return photo_id


@pytest.mark.asyncio
async def test_published_low_confidence_photo_is_in_the_main_gallery(conn):
    member = await _insert_user(conn, f"member-{uuid.uuid4().hex}@test.com")
    stranger = await _insert_user(conn, f"stranger-{uuid.uuid4().hex}@test.com")
    event = await _insert_event(conn)
    await conn.execute(
        text("INSERT INTO event_participants (event_id, user_id) VALUES (:e, :u)"),
        {"e": event, "u": member},
    )

    published = await _insert_photo(
        conn, event, visibility="public", reviewed=True
    )
    kept_private = await _insert_photo(
        conn, event, visibility="private", reviewed=True
    )
    unreviewed = await _insert_photo(
        conn, event, visibility="private", reviewed=False
    )

    querier = photo_queries.AsyncQuerier(conn)

    def ids(rows):
        return {row.id for row in rows}

    main = [
        row
        async for row in querier.list_user_photos(
            photo_queries.ListUserPhotosParams(
                user_id=member,
                column_2=None,  # type: ignore[arg-type]
                column_3="desc",
                limit=50,
                offset=0,
            )
        )
    ]
    assert published in ids(main)
    assert kept_private not in ids(main)
    assert unreviewed not in ids(main)

    filtered = [
        row
        async for row in querier.list_user_photos(
            photo_queries.ListUserPhotosParams(
                user_id=member,
                column_2=event,
                column_3="desc",
                limit=50,
                offset=0,
            )
        )
    ]
    assert published in ids(filtered)

    event_gallery = [
        row
        async for row in querier.list_event_photos_for_user(
            photo_queries.ListEventPhotosForUserParams(
                user_id=member,
                event_id=event,
                column_3="desc",
                limit=50,
                offset=0,
            )
        )
    ]
    assert published in ids(event_gallery)

    # A user who did not join the event must not see the published photo.
    stranger_photos = [
        row
        async for row in querier.list_user_photos(
            photo_queries.ListUserPhotosParams(
                user_id=stranger,
                column_2=None,  # type: ignore[arg-type]
                column_3="desc",
                limit=50,
                offset=0,
            )
        )
    ]
    assert published not in ids(stranger_photos)
