"""Links a member who just enrolled to the photos analysed before they did.

Matching happens when a photo is analysed, against the members enrolled at
that moment who joined its event. At an event the photos usually come first
and people sign up and join after, so without this they would never find
themselves. Every detected face is kept in photo_faces; on enrolment (all the
events joined) and on joining an event (that event), the member's face is
compared with them, and each photo it wins is handled the way the photo
worker would have:

- a photo with only this face goes to the member's photos (face match);
- so does a group photo where nobody else is, when the member is clearly its
  main face (see single_member_photo);
- any other group photo asks the member to approve it, and stays hidden
  until the whole group has, so it goes back to pending if others already
  had.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.logger import logger
from app.schema.internal.notification import NotificationPriority, UnifiedNotification
from app.service.single_member_photo import face_area, goes_straight_to_member
from app.service.user_notification import UserNotificationService
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_reviews as photo_review_queries
from db.generated import photos as photo_queries


# Nearest stored faces looked at per enrolment. Far above the photos one
# person appears in at an event, and it keeps the index scan bounded.
PAST_FACES_LIMIT = 2000


@dataclass(frozen=True)
class PastPhotoMatches:
    own_photos: int
    group_photos: int


@dataclass(frozen=True)
class ForgottenMatches:
    own_photos: int
    group_photos: int


class PastPhotoMatchService:
    def __init__(
        self,
        *,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        photo_approval_querier: photo_approval_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        photo_review_querier: photo_review_queries.AsyncQuerier,
        notification_service: UserNotificationService,
    ) -> None:
        self._faces = photo_face_querier
        self._approvals = photo_approval_querier
        self._photos = photo_querier
        self._reviews = photo_review_querier
        self._notifications = notification_service

    async def match_user(
        self, user_id: UUID, *, event_id: UUID | None = None
    ) -> PastPhotoMatches:
        """Link the member to the photos of the events they joined, or of
        event_id only."""
        from app.worker.photo_worker.settings import settings as worker_settings

        await self._faces.widen_face_search()
        found = [
            face
            async for face in self._faces.find_past_faces_for_user(
                user_id=user_id,
                event_id=event_id,
                max_distance=worker_settings.similarity_threshold,
                max_faces=PAST_FACES_LIMIT,
            )
        ]

        own_photos = 0
        group_photos = 0
        for face in found:
            alone = face.faces_on_photo == 1
            if alone or await self._goes_straight(face, user_id):
                await self._faces.create_face_match(
                    photo_face_id=face.photo_face_id,
                    user_id=user_id,
                    confidence=face.distance,
                )
                if not alone:
                    # Nobody else is on it, so nobody else is waited for.
                    await self._photos.update_photo_status(
                        id=face.photo_id, status="approved"
                    )
                await self._photos.clear_photo_low_confidence(id=face.photo_id)
                own_photos += 1
            else:
                approval = await self._approvals.create_photo_approval(
                    photo_id=face.photo_id, user_id=user_id, decision="pending"
                )
                if approval is None:
                    # Another run already asked this member for this photo.
                    continue
                await self._photos.update_photo_status(
                    id=face.photo_id, status="pending"
                )
                await self._photos.clear_photo_low_confidence(id=face.photo_id)
                group_photos += 1

        logger.info(
            "Past photos for user %s: %d own, %d group",
            user_id,
            own_photos,
            group_photos,
        )
        await self._notify(user_id, own_photos, group_photos)
        return PastPhotoMatches(own_photos=own_photos, group_photos=group_photos)

    async def _goes_straight(
        self, face: photo_face_queries.FindPastFacesForUserRow, user_id: UUID
    ) -> bool:
        """A group photo the member is the only member on, as its main face
        and clearly recognised: theirs, without asking them."""
        from app.worker.photo_worker.settings import settings as worker_settings

        if face.distance >= worker_settings.single_member_max_distance:
            return False  # Saves the queries below for most faces.
        others = {
            member
            async for member in self._faces.list_members_on_photo(
                photo_id=face.photo_id
            )
        } - {user_id}
        areas = {
            box.id: face_area(box.bbox)
            async for box in self._faces.list_photo_face_boxes(photo_id=face.photo_id)
        }
        straight = goes_straight_to_member(
            distance=face.distance,
            member_face_area=areas.get(face.photo_face_id),
            face_areas=areas.values(),
            other_members_on_photo=len(others),
        )
        logger.info(
            "single_member_decision photo_id=%s user_id=%s distance=%.4f "
            "decision=%s (past photos)",
            face.photo_id,
            user_id,
            face.distance,
            "own" if straight else "approval",
        )
        return straight

    async def forget_user(self, user_id: UUID) -> ForgottenMatches:
        """Before a member's new face is matched: unlink them from the photos
        their old face was matched to on its own (photos of them alone, group
        photos still waiting for their OK). Group photos they already approved
        or rejected keep that decision."""
        own_photos = len(
            [
                face_id
                async for face_id in self._faces.delete_face_matches_for_user(
                    user_id=user_id
                )
            ]
        )

        group_photo_ids = [
            photo_id
            async for photo_id in self._approvals.delete_pending_approvals_for_user(
                user_id=user_id
            )
        ]
        # The photo may now have only approvals already given: then nobody is
        # left to wait for, as when the last person approves it.
        for photo_id in group_photo_ids:
            decisions = [
                approval.decision
                async for approval in self._approvals.get_photo_approvals_by_photo_id(
                    photo_id=photo_id
                )
            ]
            if (
                decisions
                and all(d in ("approved", "overruled") for d in decisions)
                and not await self._reviews.has_open_photo_review(photo_id=photo_id)
            ):
                await self._photos.update_photo_status(id=photo_id, status="approved")

        logger.info(
            "Forgot the old face of user %s: %d own, %d group photos",
            user_id,
            own_photos,
            len(group_photo_ids),
        )
        return ForgottenMatches(
            own_photos=own_photos, group_photos=len(group_photo_ids)
        )

    async def _notify(self, user_id: UUID, own_photos: int, group_photos: int) -> None:
        # One notification per kind, not one per photo: an event can hold
        # hundreds of photos of the same person.
        if own_photos:
            title = "We found you in past photos"
            verb = "is" if own_photos == 1 else "are"
            body = f"{own_photos} {_photos(own_photos)} of you {verb} in your gallery."
            await self._send(user_id, "face_match", own_photos, title, body)
        if group_photos:
            title = "Group photos to review"
            body = (
                f"You appear in {group_photos} group {_photos(group_photos)}. "
                "Approve or reject them."
            )
            await self._send(user_id, "photo_approval", group_photos, title, body)

    async def _send(
        self, user_id: UUID, kind: str, count: int, title: str, body: str
    ) -> None:
        try:
            await self._notifications.create_notification(
                user_id=user_id,
                type=kind,
                payload={"title": title, "body": body, "count": count},
                notification=UnifiedNotification(
                    title=title,
                    body=body,
                    data={"type": kind},
                    tokens=[],
                    priority=NotificationPriority.NORMAL,
                ),
            )
        except Exception as exc:
            logger.warning(
                "Failed to notify user %s about past photos: %s", user_id, exc
            )


def _photos(count: int) -> str:
    return "photo" if count == 1 else "photos"


async def match_past_photos(
    conn: AsyncConnection,
    service: PastPhotoMatchService,
    user_id: UUID,
    *,
    event_id: UUID | None = None,
) -> None:
    """match_user in a savepoint and best effort: if it fails, what the member
    was doing (enrolling, joining an event) is still saved."""
    try:
        async with conn.begin_nested():
            await service.match_user(user_id, event_id=event_id)
    except Exception as exc:
        logger.exception("Matching past photos failed for user %s: %s", user_id, exc)
