"""A member retakes their face: what the old face picked is let go, what they
decided is kept, and the new face is matched again. Runs on a real Postgres
(pgvector), in a transaction that is rolled back."""

import uuid
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text

from app.service.past_photo_match import PastPhotoMatchService
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_reviews as photo_review_queries
from db.generated import photos as photo_queries
from tests.integration import test_match_event_participants as shared
from tests.integration.test_match_event_participants import (
    _event,
    _member,
    _photo,
    _vec,
)

pytestmark = pytest.mark.integration

conn = shared.conn  # the same rolled-back connection fixture


def _service(conn) -> PastPhotoMatchService:
    return PastPhotoMatchService(
        photo_face_querier=photo_face_queries.AsyncQuerier(conn),
        photo_approval_querier=photo_approval_queries.AsyncQuerier(conn),
        photo_querier=photo_queries.AsyncQuerier(conn),
        photo_review_querier=photo_review_queries.AsyncQuerier(conn),
        notification_service=AsyncMock(),
    )


async def _match(conn, photo_id: uuid.UUID, user_id: uuid.UUID) -> None:
    await conn.execute(
        text(
            "INSERT INTO face_matches (photo_face_id, user_id, confidence) "
            "SELECT id, :u, 0.9 FROM photo_faces WHERE photo_id = :p"
        ),
        {"p": photo_id, "u": user_id},
    )


async def _approval(conn, photo_id, user_id, decision: str) -> None:
    await conn.execute(
        text(
            "INSERT INTO photo_approvals (photo_id, user_id, decision) "
            "VALUES (:p, :u, :d)"
        ),
        {"p": photo_id, "u": user_id, "d": decision},
    )


async def _status(conn, photo_id) -> str:
    return (
        await conn.execute(
            text("SELECT status FROM photos WHERE id = :p"), {"p": photo_id}
        )
    ).scalar_one()


async def _own_photos(conn, user_id) -> set[uuid.UUID]:
    rows = await conn.execute(
        text(
            "SELECT pf.photo_id FROM face_matches fm "
            "JOIN photo_faces pf ON pf.id = fm.photo_face_id WHERE fm.user_id = :u"
        ),
        {"u": user_id},
    )
    return {row[0] for row in rows}


async def _approvals(conn, user_id) -> dict[uuid.UUID, str]:
    rows = await conn.execute(
        text("SELECT photo_id, decision FROM photo_approvals WHERE user_id = :u"),
        {"u": user_id},
    )
    return {row[0]: row[1] for row in rows}


async def test_retaking_the_face_lets_go_of_what_the_old_face_picked(conn) -> None:
    event = await _event(conn)
    # Sara's first selfie was bad: it looked like axis 1, she is really axis 5.
    sara = await _member(conn, 1, event)
    karim = await _member(conn, 2, event)

    wrong_alone = await _photo(conn, event, 1)
    really_her = await _photo(conn, event, 5)
    await _match(conn, wrong_alone, sara)

    waiting = await _photo(conn, event, 1, 2)
    await conn.execute(
        text("UPDATE photos SET status = 'pending' WHERE id = :p"), {"p": waiting}
    )
    await _approval(conn, waiting, sara, "pending")
    await _approval(conn, waiting, karim, "approved")

    decided = await _photo(conn, event, 1, 2)
    await _approval(conn, decided, sara, "approved")
    await _approval(conn, decided, karim, "approved")

    service = _service(conn)
    forgotten = await service.forget_user(sara)
    await conn.execute(
        text("UPDATE users SET face_embedding = CAST(:e AS vector) WHERE id = :u"),
        {"e": _vec(5), "u": sara},
    )
    await service.match_user(sara)

    assert forgotten.own_photos == 1 and forgotten.group_photos == 1
    # The new face finds her photo, and not the one the old face picked.
    assert await _own_photos(conn, sara) == {really_her}
    # Only Karim was left on the waiting photo and he approved it.
    assert await _status(conn, waiting) == "approved"
    # What she decided herself stays.
    assert (await _approvals(conn, sara)).get(decided) == "approved"
    assert waiting not in await _approvals(conn, sara)


async def test_a_photo_still_waiting_for_someone_else_stays_pending(conn) -> None:
    event = await _event(conn)
    sara = await _member(conn, 1, event)
    karim = await _member(conn, 2, event)
    photo = await _photo(conn, event, 1, 2)
    await conn.execute(
        text("UPDATE photos SET status = 'pending' WHERE id = :p"), {"p": photo}
    )
    await _approval(conn, photo, sara, "pending")
    await _approval(conn, photo, karim, "pending")

    await _service(conn).forget_user(sara)

    assert await _status(conn, photo) == "pending"
    assert await _approvals(conn, karim) == {photo: "pending"}
