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
from db.generated import photos as photo_queries

if TYPE_CHECKING:
    from app.service.user_notification import UserNotificationService


class PhotoApprovalService:
    def __init__(
        self,
        *,
        photo_approval_querier: photo_approval_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        storage_service: StagedUploadStorageService,
        audit_service: AuditService | None = None,
        variant_service: PhotoVariantService | None = None,
        notification_service: "UserNotificationService | None" = None,
    ) -> None:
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
    ) -> str:
        updated = await self._approval_querier.update_photo_approval_decision(
            photo_id=photo_id,
            decision=decision,
            user_id=user_id,
        )
        if updated is None:
            raise AppException.not_found("Photo approval not found")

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

        rejected = [a for a in approvals if a.decision == "rejected"]
        if rejected:
            await self._photo_querier.update_photo_status(
                id=photo_id, status="rejected"
            )
            await self._delete_photo_storage(photo_id)
            # Nobody will see it again, so keep no face data from it either:
            # the embeddings of everyone on it, and their matches (cascade).
            await self._photo_face_querier.delete_photo_faces_by_photo_id(
                photo_id=photo_id
            )
            # A rejection removes the photo for everyone: clear the remaining
            # approvals so it no longer appears in any user's approval list.
            await self._approval_querier.delete_photo_approvals_by_photo_id(
                photo_id=photo_id
            )
            # Issue #146: tell the others the group photo is gone.
            await self._notify(
                [a.user_id for a in approvals if a.user_id != user_id],
                "photo_rejected",
                photo_id,
            )
            return "rejected"

        pending = [a for a in approvals if a.decision == "pending"]
        if pending:
            return "pending"

        await self._photo_querier.update_photo_status(id=photo_id, status="approved")
        # Issue #145/#146: everyone in it hears that the photo is now out.
        await self._notify([a.user_id for a in approvals], "photo_fully_approved", photo_id)
        return "approved"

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

    async def _notify(self, user_ids: list[UUID], kind: str, photo_id: UUID) -> None:
        if self._notifications is None:
            return
        from app.schema.internal.notification import UnifiedNotification

        texts = {
            "photo_fully_approved": ("Group photo approved", "Everyone said yes. It is now in your gallery."),
            "photo_rejected": ("Group photo removed", "Someone in it said no, so nobody will see it."),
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
