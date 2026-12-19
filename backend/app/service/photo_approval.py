from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from app.core.constant import AuditEventType
from app.core.exceptions import AppException
from app.core.logger import logger
from app.service.audit import AuditService
from app.service.photo_variants import PhotoVariantService
from app.service.staged_upload_storage import StagedUploadStorageService
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_reviews as photo_review_queries
from db.generated import photos as photo_queries
from db.generated import staff_user as staff_user_queries
from db.generated.models import PhotoReview

if TYPE_CHECKING:
    from app.service.staff_notifications import StaffNotificationsService
    from app.service.user_notification import UserNotificationService


class PhotoApprovalService:
    def __init__(
        self,
        *,
        photo_approval_querier: photo_approval_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        photo_review_querier: photo_review_queries.AsyncQuerier,
        storage_service: StagedUploadStorageService,
        audit_service: AuditService | None = None,
        variant_service: PhotoVariantService | None = None,
        notification_service: "UserNotificationService | None" = None,
        staff_user_querier: staff_user_queries.AsyncQuerier | None = None,
        staff_notifications_service: "StaffNotificationsService | None" = None,
    ) -> None:
        self._review_querier = photo_review_querier
        self._staff_user_querier = staff_user_querier
        self._staff_notifications = staff_notifications_service
        self._notifications = notification_service
        self._approval_querier = photo_approval_querier
        self._photo_querier = photo_querier
        self._photo_face_querier = photo_face_querier
        self._storage_service = storage_service
        self._audit_service = audit_service
        self._variant_service = variant_service or PhotoVariantService()

    async def decide(
        self,
        *,
        photo_id: UUID,
        user_id: UUID,
        decision: str,
        reason: str | None = None,
        note: str | None = None,
    ) -> str:
        await self._photo_querier.lock_photos(photo_ids=[photo_id])
        updated = await self._approval_querier.update_photo_approval_decision(
            photo_id=photo_id,
            decision=decision,
            user_id=user_id,
        )
        if updated is None:
            raise AppException.not_found("Photo approval not found")
        await self._clear_approval_notification(user_id=user_id, photo_id=photo_id)

        if self._audit_service is not None:
            await self._audit_service.create_record(
                event_type=AuditEventType.PHOTO_APPROVAL_DECIDED,
                user_id=user_id,
                metadata={"photo_id": str(photo_id), "decision": decision},
            )

        approvals = []
        async for a in self._approval_querier.get_photo_approvals_by_photo_id(
            photo_id=photo_id
        ):
            approvals.append(a)

        if decision == "approved":
            await self._review_querier.delete_removal_request(
                photo_id=photo_id, user_id=user_id
            )

        if any(a.decision == "rejected" for a in approvals):
            # Hidden until the team decides; nothing is deleted yet.
            await self._photo_querier.update_photo_status(id=photo_id, status="pending")
            review = await self._review_querier.open_photo_review(
                photo_id=photo_id, requested_by=user_id
            )
            if decision == "rejected":
                await self._review_querier.save_removal_request(
                    user_id=user_id, reason=reason, note=note, photo_id=photo_id
                )
            if review is not None:
                await self._notify_reviewers(review)
            return "in_review"

        # The only person refusing it may just have changed their mind.
        if decision == "approved" and await self._still_in_review(photo_id):
            return "in_review"

        pending = [a for a in approvals if a.decision == "pending"]
        if pending:
            return "pending"

        await self._photo_querier.update_photo_status(id=photo_id, status="approved")
        # Issue #145/#146: everyone in it hears that the photo is now out.
        await self._notify([a.user_id for a in approvals], "photo_fully_approved", photo_id)
        return "approved"

    async def _still_in_review(self, photo_id: UUID) -> bool:
        """Nobody on the photo refuses it any more: withdraw the request to
        remove it. True if it stays open, because a member who has since
        deleted their account had refused: only the team can publish it."""
        await self._review_querier.withdraw_photo_review(photo_id=photo_id)
        return bool(await self._review_querier.has_open_photo_review(photo_id=photo_id))

    async def settle(
        self, photo_id: UUID, *, publish_if_nobody_left: bool = True
    ) -> str:
        """The status of a group photo after a member was taken off it (they
        said it is not them, removed their face or deleted their account),
        from the answers of those still on it.

        Someone left refusing it: it stays with the team. Otherwise any open
        request to remove it is withdrawn (the member who left may have been
        the one asking), and the photo waits for the others or goes out. With
        publish_if_nobody_left=False, a photo nobody is asked about any more
        keeps its status, like the group photos nobody was recognised on."""
        await self._photo_querier.lock_photos(photo_ids=[photo_id])
        approvals = [
            a
            async for a in self._approval_querier.get_photo_approvals_by_photo_id(
                photo_id=photo_id
            )
        ]
        if any(a.decision == "rejected" for a in approvals):
            return "in_review"
        if await self._still_in_review(photo_id):
            return "in_review"
        if any(a.decision == "pending" for a in approvals):
            await self._photo_querier.update_photo_status(id=photo_id, status="pending")
            return "pending"
        if not approvals and not publish_if_nobody_left:
            return "unchanged"

        photo = await self._photo_querier.get_photo_by_id(id=photo_id)
        if photo is not None and photo.status != "approved":
            await self._photo_querier.update_photo_status(id=photo_id, status="approved")
            # It was waiting only for the member who left: the others hear it
            # is out, as when the last of them approves it.
            await self._notify(
                [a.user_id for a in approvals], "photo_fully_approved", photo_id
            )
        return "approved"

    async def list_reviews(
        self, *, status: str, limit: int, offset: int
    ) -> tuple[int, list[photo_review_queries.ListPhotoReviewsRow]]:
        """The group photos members asked to remove, to decide on or decided."""
        total = await self._review_querier.count_photo_reviews(status=status)
        items = [
            r
            async for r in self._review_querier.list_photo_reviews(
                status=status, limit_count=limit, offset_count=offset
            )
        ]
        return total or 0, items

    async def publish_reviewed(self, review_id: UUID, *, staff_id: UUID) -> PhotoReview:
        """The team refuses the removal request: the photo is published."""
        review = await self._close_review(review_id, status="approved", staff_id=staff_id)
        members = await self._members_of(review.photo_id)
        await self._approval_querier.overrule_approvals(photo_id=review.photo_id)
        await self._photo_querier.update_photo_status(
            id=review.photo_id, status="approved"
        )
        await self._notify(members, "photo_published_by_team", review.photo_id)
        return review

    async def remove_reviewed(self, review_id: UUID, *, staff_id: UUID) -> PhotoReview:
        """The team accepts the removal request: the photo is gone for everyone."""
        review = await self._close_review(review_id, status="rejected", staff_id=staff_id)
        await self.remove_photo(review.photo_id)
        return review

    async def remove_photo(self, photo_id: UUID) -> None:
        """Delete a photo for everyone: its files, face data and approvals."""
        members = await self._members_of(photo_id)
        await self._photo_querier.update_photo_status(id=photo_id, status="rejected")
        await self._delete_photo_storage(photo_id)
        # Nobody will see it again, so keep no face data from it either:
        # the embeddings of everyone on it, and their matches (cascade).
        await self._photo_face_querier.delete_photo_faces_by_photo_id(photo_id=photo_id)
        await self._approval_querier.delete_photo_approvals_by_photo_id(
            photo_id=photo_id
        )
        # Issue #146: tell everyone in it the group photo is gone.
        await self._notify(members, "photo_rejected", photo_id)

    async def _close_review(
        self, review_id: UUID, *, status: str, staff_id: UUID
    ) -> PhotoReview:
        review = await self._review_querier.decide_photo_review(
            status=status, reviewed_by=staff_id, id=review_id
        )
        if review is not None:
            return review
        if await self._review_querier.get_photo_review(id=review_id) is None:
            raise AppException.not_found("Photo review not found")
        raise AppException.conflict("This photo was already reviewed")

    async def _members_of(self, photo_id: UUID) -> list[UUID]:
        return [
            a.user_id
            async for a in self._approval_querier.get_photo_approvals_by_photo_id(
                photo_id=photo_id
            )
        ]

    async def _notify_reviewers(self, review: PhotoReview) -> None:
        if self._staff_user_querier is None or self._staff_notifications is None:
            return
        async for staff_id in self._staff_user_querier.list_reviewer_ids():
            await self._staff_notifications.create_notification(
                staff_user_id=staff_id,
                type="photo_review_requested",
                payload={
                    "title": "Someone asked to remove a group photo",
                    "message": "Accept or refuse the request on the Requests page.",
                    "photo_review_id": str(review.id),
                    "photo_id": str(review.photo_id),
                },
            )

    async def decide_many(
        self,
        *,
        user_id: UUID,
        decision: str,
        photo_ids: list[UUID] | None = None,
        event_id: UUID | None = None,
    ) -> dict[str, str]:
        """Issue #146 "Approve all": the given photos, or every photo waiting
        for this member (in one event if given). Returns each photo's status."""
        if photo_ids is None:
            photo_ids = [
                pid
                async for pid in self._approval_querier.list_pending_approval_photo_ids_for_user(
                    user_id=user_id, event_id=event_id
                )
            ]
        # All at once, in one order: see LockPhotos.
        await self._photo_querier.lock_photos(photo_ids=photo_ids)
        results: dict[str, str] = {}
        for pid in dict.fromkeys(photo_ids):
            try:
                results[str(pid)] = await self.decide(
                    photo_id=pid, user_id=user_id, decision=decision
                )
            except Exception as exc:  # one missing approval must not stop the rest
                logger.info("Skipped photo %s in a bulk decision: %s", pid, exc)
                results[str(pid)] = "skipped"
        return results

    async def _clear_approval_notification(
        self, *, user_id: UUID, photo_id: UUID
    ) -> None:
        """Decided: the member's "photo approval" notification has nothing left
        to ask, wherever the decision came from (approvals page, Accept all,
        notifications page, the app)."""
        if self._notifications is not None:
            await self._notifications.mark_photo_approval_read(
                user_id=user_id, photo_id=photo_id
            )

    async def _notify(self, user_ids: list[UUID], kind: str, photo_id: UUID) -> None:
        if self._notifications is None:
            return
        from app.schema.internal.notification import UnifiedNotification

        texts = {
            "photo_fully_approved": ("Group photo approved", "Everyone said yes. It is now in your gallery."),
            "photo_published_by_team": ("Group photo published", "The team reviewed a request to remove it and kept it."),
            "photo_rejected": ("Group photo removed", "The team accepted a request to remove it."),
        }
        title, body = texts[kind]
        for uid in dict.fromkeys(user_ids):
            try:
                await self._notifications.create_notification(
                    user_id=uid,
                    type=kind,
                    payload={"photo_id": str(photo_id), "title": title, "body": body},
                    notification=UnifiedNotification(
                        title=title,
                        body=body,
                        data={"photo_id": str(photo_id), "type": kind},
                        tokens=[],
                    ),
                )
            except Exception as exc:
                logger.warning("Failed to notify %s about photo %s: %s", uid, photo_id, exc)

    async def expire_stale(self, timeout_days: int) -> int:
        count = 0
        async for _ in self._approval_querier.expire_stale_approvals(
            timeout_days=timeout_days
        ):
            count += 1
        if count:
            logger.info("Auto-expired %d stale pending photo(s)", count)
        return count

    async def _delete_photo_storage(self, photo_id: UUID) -> None:
        photo = await self._photo_querier.get_photo_by_id(id=photo_id)
        if photo is None:
            return
        try:
            await self._storage_service.delete_storage_key(photo.storage_key)
            logger.info("Deleted storage for rejected photo %s", photo_id)
        except Exception as exc:
            logger.warning("Failed to delete storage for photo %s: %s", photo_id, exc)
        await self._variant_service.delete(photo_id)
