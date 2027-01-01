"""A member says "this is not me" about a photo the matching gave them.

The photo leaves their gallery only: the others on it keep it. The member is
never linked to it again (see the photo_not_me_reports exclusions in the
matching queries), and the face is offered to whoever of the event looks most
like it after them, as the photo worker would have decided without them.

Each report is kept with how close the match was: the measured mistakes the
match threshold can be tuned from (issue #111).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.exceptions import AppException
from app.core.logger import logger
from app.schema.internal.notification import NotificationPriority, UnifiedNotification
from app.service.photo_approval import PhotoApprovalService
from app.service.single_member_photo import face_area, goes_straight_to_member
from app.service.user_notification import UserNotificationService
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_not_me_reports as report_queries
from db.generated import photo_reviews as photo_review_queries
from db.generated import photos as photo_queries

ReportKind = Literal["own", "group"]


@dataclass(frozen=True)
class NotMeResult:
    # own: a photo of them alone; group: a group photo they were asked about.
    kind: ReportKind
    # Members the photo went to in their place.
    reassigned: int


class NotMeService:
    def __init__(
        self,
        *,
        conn: AsyncConnection,
        report_querier: report_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        photo_approval_querier: photo_approval_queries.AsyncQuerier,
        photo_review_querier: photo_review_queries.AsyncQuerier,
        photo_approval_service: PhotoApprovalService,
        notification_service: UserNotificationService,
    ) -> None:
        self._conn = conn
        self._reports = report_querier
        self._photos = photo_querier
        self._faces = photo_face_querier
        self._approvals = photo_approval_querier
        self._reviews = photo_review_querier
        self._approval_service = photo_approval_service
        self._notifications = notification_service

    async def linked_photo_ids(
        self, *, user_id: UUID, photo_ids: list[UUID]
    ) -> set[UUID]:
        """Which of these photos the matching gave the member: those they can
        report as not them."""
        if not photo_ids:
            return set()
        return {
            photo_id
            async for photo_id in self._reports.list_photos_linked_to_member(
                user_id=user_id, photo_ids=photo_ids
            )
        }

    async def report(self, *, user_id: UUID, photo_id: UUID) -> NotMeResult:
        """Take the member off the photo and remember it is not them."""
        if photo_id not in await self.linked_photo_ids(
            user_id=user_id, photo_ids=[photo_id]
        ):
            raise AppException.not_found("This photo was not matched to you")

        # Measured before anything changes, for the threshold (#111).
        distance = await self._reports.closest_face_distance_for_member(
            user_id=user_id, photo_id=photo_id
        )

        unmatched = [
            face_id
            async for face_id in self._reports.delete_member_face_matches_on_photo(
                photo_id=photo_id, user_id=user_id
            )
        ]
        approval = await self._reports.delete_member_approval_on_photo(
            photo_id=photo_id, user_id=user_id
        )
        if approval is not None:
            await self._notifications.mark_photo_approval_read(
                user_id=user_id, photo_id=photo_id
            )
        # Their request to have the photo removed, if any, goes with them.
        await self._reviews.delete_removal_request(photo_id=photo_id, user_id=user_id)
        await self._reports.remove_favorite_of_reported_photo(
            user_id=user_id, photo_id=photo_id
        )
        await self._reports.remove_reported_photo_from_albums(
            user_id=user_id, photo_id=photo_id
        )

        kind: ReportKind = "group" if approval is not None else "own"
        await self._reports.create_not_me_report(
            photo_id=photo_id, user_id=user_id, distance=distance, kind=kind
        )
        # Whoever looks most like the face next is asked first, so the group
        # photo is settled with their answer still to come: it must not go
        # out, and tell the others it did, just before going back to waiting.
        reassigned = await self._reassign(photo_id)
        if approval is not None:
            await self._approval_service.settle(photo_id)
        logger.info(
            "Member %s said photo %s is not them (%s, distance %s, %d face(s) "
            "unmatched); given to %d other member(s)",
            user_id,
            photo_id,
            kind,
            f"{distance:.4f}" if distance is not None else "n/a",
            len(unmatched),
            reassigned,
        )
        return NotMeResult(kind=kind, reassigned=reassigned)

    async def _reassign(self, photo_id: UUID) -> int:
        """Give the faces of the photo nobody is on any more to the participant
        who looks most like each, as the photo worker does: a photo of one face
        goes straight to their photos, a group photo asks them to approve it."""
        from app.worker.photo_worker.settings import settings as worker_settings

        candidates = sorted(
            [
                c
                async for c in self._reports.find_rematch_candidates(
                    photo_id=photo_id,
                    max_distance=worker_settings.similarity_threshold,
                )
            ],
            key=lambda c: c.distance,
        )
        if not candidates:
            return 0

        faces_on_photo = await self._reports.count_faces_on_photo(photo_id=photo_id)
        # One face per member, the closest (candidates are sorted).
        chosen: dict[UUID, report_queries.FindRematchCandidatesRow] = {}
        for candidate in candidates:
            if not candidate.already_linked:
                chosen.setdefault(candidate.user_id, candidate)
        own = faces_on_photo == 1 or await self._goes_straight(
            photo_id, list(chosen.values())
        )
        reassigned = 0
        for candidate in chosen.values():
            if own:
                await self._faces.create_face_match(
                    photo_face_id=candidate.photo_face_id,
                    user_id=candidate.user_id,
                    confidence=candidate.distance,
                )
                await self._photos.update_photo_status(id=photo_id, status="approved")
                await self._send(
                    candidate.user_id,
                    "face_match",
                    photo_id,
                    "You were found in a photo",
                    "It is in your gallery.",
                )
            else:
                created = await self._approvals.create_photo_approval(
                    photo_id=photo_id, user_id=candidate.user_id, decision="pending"
                )
                if created is None:
                    continue
                # Hidden again until they answer, like any group photo.
                await self._photos.update_photo_status(id=photo_id, status="pending")
                await self._send(
                    candidate.user_id,
                    "photo_approval",
                    photo_id,
                    "You were found in a photo",
                    "Tap to review and approve or reject",
                )
            reassigned += 1
        return reassigned

    async def _goes_straight(
        self, photo_id: UUID, chosen: list[report_queries.FindRematchCandidatesRow]
    ) -> bool:
        """A group photo that only one member is now given, with nobody else
        on it: theirs without asking, when single_member_photo says so."""
        if len(chosen) != 1:
            return False
        (candidate,) = chosen
        on_photo = [
            member
            async for member in self._faces.list_members_on_photo(photo_id=photo_id)
        ]
        areas = {
            box.id: face_area(box.bbox)
            async for box in self._faces.list_photo_face_boxes(photo_id=photo_id)
        }
        straight = goes_straight_to_member(
            distance=candidate.distance,
            member_face_area=areas.get(candidate.photo_face_id),
            face_areas=areas.values(),
            other_members_on_photo=len(on_photo),
        )
        logger.info(
            "single_member_decision photo_id=%s user_id=%s distance=%.4f "
            "decision=%s (not me)",
            photo_id,
            candidate.user_id,
            candidate.distance,
            "own" if straight else "approval",
        )
        return straight

    async def _send(
        self, user_id: UUID, kind: str, photo_id: UUID, title: str, body: str
    ) -> None:
        # Best effort, as in the photo worker: the match must not be lost
        # because a notification could not be stored or sent. The savepoint
        # keeps a failed insert from aborting the request's transaction.
        try:
            async with self._conn.begin_nested():
                await self._notifications.create_notification(
                    user_id=user_id,
                    type=kind,
                    payload={"photo_id": str(photo_id)},
                    notification=UnifiedNotification(
                        title=title,
                        body=body,
                        data={"photo_id": str(photo_id), "type": kind},
                        tokens=[],
                        priority=NotificationPriority.NORMAL,
                    ),
                )
        except Exception as exc:
            logger.warning(
                "Failed to notify user %s about photo %s: %s", user_id, photo_id, exc
            )

    async def list_reports(
        self, *, limit: int, offset: int
    ) -> tuple[int, list[report_queries.ListNotMeReportsRow]]:
        total = await self._reports.count_not_me_reports()
        items = [
            r
            async for r in self._reports.list_not_me_reports(
                limit_count=limit, offset_count=offset
            )
        ]
        return total or 0, items
