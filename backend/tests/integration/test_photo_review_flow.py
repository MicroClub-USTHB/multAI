"""A refused group photo goes to the team instead of being deleted.

Real PostgreSQL; MinIO and notifications are mocked. Everything runs in one
transaction that is rolled back.
"""

import datetime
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
from app.service.photo_approval import PhotoApprovalService
from app.service.staff_notifications import StaffNotificationsService
from db.generated import events as event_queries
from db.generated import photo_approvals as approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_reviews as review_queries
from db.generated import photos as photo_queries
from db.generated import staff_notifications as staff_notification_queries
from db.generated import staff_user as staff_queries
from db.generated import user as user_queries

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


@dataclass
class Scene:
    conn: AsyncConnection
    service: PhotoApprovalService
    storage: AsyncMock
    notifications: AsyncMock
    photo_id: uuid.UUID
    lead_id: uuid.UUID
    staff_id: uuid.UUID
    refuser: uuid.UUID
    others: list[uuid.UUID]

    async def status(self) -> str:
        photo = await photo_queries.AsyncQuerier(self.conn).get_photo_by_id(
            id=self.photo_id
        )
        assert photo is not None
        return str(getattr(photo.status, "value", photo.status))

    async def refuse(
        self,
        user_id: uuid.UUID | None = None,
        reason: str | None = None,
        note: str | None = None,
    ) -> str:
        return await self.service.decide(
            photo_id=self.photo_id,
            user_id=user_id or self.refuser,
            decision="rejected",
            reason=reason,
            note=note,
        )

    async def approve(self, user_id: uuid.UUID) -> str:
        return await self.service.decide(
            photo_id=self.photo_id, user_id=user_id, decision="approved"
        )

    async def reviews(
        self, status: str = "pending"
    ) -> list[review_queries.ListPhotoReviewsRow]:
        _, items = await self.service.list_reviews(status=status, limit=100, offset=0)
        return [r for r in items if r.photo_id == self.photo_id]

    async def review_id(self) -> uuid.UUID:
        (review,) = await self.reviews()
        return review.id

    async def gallery(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        return [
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
        ]


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    engine = create_async_engine(
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    sa_event.listen(engine.sync_engine, "connect", _register_jsonb_codec)
    async with engine.connect() as conn:
        staff = staff_queries.AsyncQuerier(conn)
        lead = await staff.create_multi(
            email=f"{uuid.uuid4()}@test.com", password="x", role="multi_team_lead"
        )
        member_of_staff = await staff.create_multi(
            email=f"{uuid.uuid4()}@test.com", password="x", role="multi"
        )
        assert lead is not None and member_of_staff is not None
        now = datetime.datetime.now(datetime.timezone.utc)
        event = await event_queries.AsyncQuerier(conn).create_event(
            event_queries.CreateEventParams(
                name="Hackathon",
                event_code=uuid.uuid4().hex[:8],
                event_date=now,
                end_date=now + datetime.timedelta(days=1),
                status="scheduled",
                created_by=lead.id,
            )
        )
        assert event is not None
        photo = await photo_queries.AsyncQuerier(conn).create_photo(
            photo_queries.CreatePhotoParams(
                event_id=event.id,
                storage_key=f"test/{uuid.uuid4()}.jpg",
                source="direct",
                taken_at=None,
                day_number=None,
                visibility="private",
            )
        )
        assert photo is not None
        users = []
        for _ in range(3):
            user = await user_queries.AsyncQuerier(conn).create_user(
                email=f"{uuid.uuid4()}@test.com", hashed_password="x", discord_id=None
            )
            assert user is not None
            users.append(user.id)
            await approval_queries.AsyncQuerier(conn).create_photo_approval(
                photo_id=photo.id, user_id=user.id, decision="pending"
            )
        await conn.execute(
            text(
                "INSERT INTO photo_faces (photo_id, face_index, embedding) "
                "VALUES (:id, 0, CAST(:e AS vector))"
            ),
            {"id": photo.id, "e": "[" + ",".join(["0.1"] * 512) + "]"},
        )
        storage, notifications = AsyncMock(), AsyncMock()
        yield Scene(
            conn=conn,
            service=PhotoApprovalService(
                photo_approval_querier=approval_queries.AsyncQuerier(conn),
                photo_querier=photo_queries.AsyncQuerier(conn),
                photo_face_querier=photo_face_queries.AsyncQuerier(conn),
                photo_review_querier=review_queries.AsyncQuerier(conn),
                storage_service=storage,
                variant_service=AsyncMock(),
                notification_service=notifications,
                staff_user_querier=staff,
                staff_notifications_service=StaffNotificationsService(
                    notification_querier=staff_notification_queries.AsyncQuerier(conn)
                ),
            ),
            storage=storage,
            notifications=notifications,
            photo_id=photo.id,
            lead_id=lead.id,
            staff_id=member_of_staff.id,
            refuser=users[0],
            others=users[1:],
        )
        await conn.rollback()
    await engine.dispose()


async def test_a_refusal_hides_the_photo_and_asks_the_team(scene: Scene) -> None:
    assert await scene.refuse() == "in_review"

    assert await scene.status() == "pending"
    scene.storage.delete_storage_key.assert_not_awaited()
    (review,) = await scene.reviews()
    assert review.requested_by == scene.refuser
    assert review.event_name == "Hackathon"
    assert (review.people, review.accepted, review.refused) == (3, 0, 1)
    for user_id in [scene.refuser, *scene.others]:
        assert await scene.gallery(user_id) == []


async def test_leads_are_notified_and_other_staff_are_not(scene: Scene) -> None:
    await scene.refuse()

    async def types(staff_id: uuid.UUID) -> list[str]:
        q = staff_notification_queries.AsyncQuerier(scene.conn)
        return [
            n.type
            async for n in q.list_staff_notifications_by_staff_user_id(
                staff_user_id=staff_id
            )
        ]

    assert await types(scene.lead_id) == ["photo_review_requested"]
    assert await types(scene.staff_id) == []


async def test_a_second_refusal_keeps_one_request(scene: Scene) -> None:
    await scene.refuse()
    assert await scene.refuse(scene.others[0]) == "in_review"

    (review,) = await scene.reviews()
    assert review.requested_by == scene.refuser
    assert review.refused == 2


async def test_the_last_yes_does_not_publish_a_refused_photo(scene: Scene) -> None:
    await scene.refuse()
    for user_id in scene.others:
        assert await scene.approve(user_id) == "in_review"
    assert await scene.status() == "pending"


async def test_a_refused_photo_is_never_approved_by_the_timeout(scene: Scene) -> None:
    await scene.refuse()
    await scene.conn.execute(
        text("UPDATE photos SET created_at = now() - interval '30 days' WHERE id = :id"),
        {"id": scene.photo_id},
    )
    await scene.service.expire_stale(timeout_days=7)
    assert await scene.status() == "pending"


async def test_the_refuser_can_change_their_mind(scene: Scene) -> None:
    await scene.refuse()
    assert await scene.approve(scene.refuser) == "pending"
    assert await scene.reviews() == []
    for user_id in scene.others:
        await scene.approve(user_id)
    assert await scene.status() == "approved"


async def test_the_team_publishes_the_photo(scene: Scene) -> None:
    await scene.refuse()
    await scene.service.publish_reviewed(await scene.review_id(), staff_id=scene.lead_id)

    assert await scene.status() == "approved"
    scene.storage.delete_storage_key.assert_not_awaited()
    everyone = {scene.refuser, *scene.others}
    for user_id in everyone:
        assert await scene.gallery(user_id) == [scene.photo_id]
    told = scene.notifications.create_notification.await_args_list
    assert {c.kwargs["user_id"] for c in told} == everyone
    (done,) = await scene.reviews("approved")
    assert done.reviewed_by == scene.lead_id
    # Nobody is left with a question about it, and the decision stands.
    for user_id in everyone:
        rows = approval_queries.AsyncQuerier(
            scene.conn
        ).list_approvals_by_user_and_status(
            user_id=user_id, limit=50, offset=0, status=None
        )
        assert [r async for r in rows] == []
    with pytest.raises(HTTPException):
        await scene.refuse()


async def test_the_team_removes_the_photo(scene: Scene) -> None:
    await scene.refuse()
    await scene.service.remove_reviewed(await scene.review_id(), staff_id=scene.lead_id)

    assert await scene.status() == "rejected"
    scene.storage.delete_storage_key.assert_awaited_once()
    faces = await scene.conn.execute(
        text("SELECT COUNT(*) FROM photo_faces WHERE photo_id = :id"),
        {"id": scene.photo_id},
    )
    assert faces.scalar_one() == 0
    (done,) = await scene.reviews("rejected")
    assert done.reviewed_by == scene.lead_id


async def test_a_request_is_decided_once(scene: Scene) -> None:
    await scene.refuse()
    review_id = await scene.review_id()
    await scene.service.publish_reviewed(review_id, staff_id=scene.lead_id)
    with pytest.raises(HTTPException) as again:
        await scene.service.remove_reviewed(review_id, staff_id=scene.lead_id)
    assert again.value.status_code == 409
    assert await scene.status() == "approved"
    with pytest.raises(HTTPException) as missing:
        await scene.service.publish_reviewed(uuid.uuid4(), staff_id=scene.lead_id)
    assert missing.value.status_code == 404


async def test_someone_who_had_accepted_can_still_object_after_publication(
    scene: Scene,
) -> None:
    accepted = scene.others[0]
    await scene.approve(accepted)
    await scene.refuse()
    await scene.service.publish_reviewed(await scene.review_id(), staff_id=scene.lead_id)

    assert await scene.refuse(accepted) == "in_review"
    assert await scene.status() == "pending"
    assert len(await scene.reviews()) == 1


def _reasons(review: review_queries.ListPhotoReviewsRow) -> list[tuple[str, str]]:
    return [(r["reason"], r["note"]) for r in review.requests]


async def test_the_team_sees_why_each_member_asked(scene: Scene) -> None:
    await scene.refuse(reason="looks")
    await scene.refuse(scene.others[0], reason="other", note="My badge is readable")
    (review,) = await scene.reviews()
    assert _reasons(review) == [("looks", None), ("other", "My badge is readable")]

    # Asking again replaces the reason; changing one's mind withdraws it.
    await scene.refuse(reason="privacy")
    await scene.approve(scene.others[0])
    (review,) = await scene.reviews()
    assert _reasons(review) == [("privacy", None)]


async def test_reasons_stay_after_the_photo_is_removed(scene: Scene) -> None:
    await scene.refuse(reason="not_me")
    await scene.service.remove_reviewed(await scene.review_id(), staff_id=scene.lead_id)
    (done,) = await scene.reviews("rejected")
    assert _reasons(done) == [("not_me", None)]


async def test_apps_that_send_no_reason_still_work(scene: Scene) -> None:
    await scene.refuse()
    (review,) = await scene.reviews()
    assert _reasons(review) == [(None, None)]
