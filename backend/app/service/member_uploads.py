"""Photos members send from an event (issue #147).

A member who joined an event sends a photo; it waits in staging until staff
approve it (then it becomes an event photo, analysed and matched like any
other) or reject it (then the staged file is deleted). The member is told
either way.
"""

import json
import uuid
from pathlib import Path
from typing import Any

from app.core.exceptions import AppException
from app.core.logger import logger
from app.infra.minio import ObjectStream
from app.infra.nats import NatsClient, NatsSubjects
from app.service.staged_upload_storage import StagedUploadStorageService
from app.service.user_notification import UserNotificationService
from db.generated import event_participant as participant_queries
from db.generated import member_uploads as upload_queries
from db.generated import photos as photo_queries
from db.generated.models import MemberUpload

# Per member per hour, so the review queue stays human-sized.
MAX_UPLOADS_PER_HOUR = 30


class MemberUploadService:
    def __init__(
        self,
        *,
        querier: upload_queries.AsyncQuerier,
        participant_querier: participant_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        storage: StagedUploadStorageService,
        notifications: UserNotificationService | None = None,
    ) -> None:
        self.q = querier
        self.participants = participant_querier
        self.photos = photo_querier
        self.storage = storage
        self.notifications = notifications

    @staticmethod
    def staging_key(upload_id: uuid.UUID, filename: str) -> str:
        return f"staging/member-uploads/{upload_id}{Path(filename).suffix.lower()}"

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        data: bytes,
        content_type: str,
        filename: str,
    ) -> MemberUpload:
        if not await self.participants.is_user_in_event(event_id=event_id, user_id=user_id):
            raise AppException.forbidden("Join the event before sending photos to it")
        if (await self.q.count_recent_member_uploads(user_id=user_id) or 0) >= MAX_UPLOADS_PER_HOUR:
            raise AppException.too_many_requests(
                f"You can send up to {MAX_UPLOADS_PER_HOUR} photos an hour"
            )
        upload_id = uuid.uuid4()
        key = self.staging_key(upload_id, filename)
        await self.storage.bucket.put_bytes(
            data=data, object_name=key, content_type=content_type, filename=filename
        )
        try:
            row = await self.q.create_member_upload(
                upload_queries.CreateMemberUploadParams(
                    id=upload_id,
                    user_id=user_id,
                    event_id=event_id,
                    storage_key=key,
                    filename=filename,
                    content_type=content_type,
                )
            )
        except Exception:
            await self._delete_quietly(key)
            raise
        if row is None:
            await self._delete_quietly(key)
            raise AppException.internal_error("Failed to save the upload")
        return row

    async def list_mine(self, user_id: uuid.UUID, *, limit: int, offset: int) -> list[Any]:
        return [r async for r in self.q.list_member_uploads_by_user(user_id=user_id, limit=limit, offset=offset)]

    async def list_for_review(self, *, status: str, limit: int, offset: int) -> list[Any]:
        return [
            r
            async for r in self.q.list_member_uploads_for_review(
                status=status, limit_count=limit, offset_count=offset
            )
        ]

    async def preview(self, upload_id: uuid.UUID) -> ObjectStream:
        upload = await self._get(upload_id)
        if upload.status != "pending":
            raise AppException.not_found("Only pending uploads have a preview")
        return await self.storage.bucket.open(upload.storage_key)

    async def approve(self, upload_id: uuid.UUID, *, staff_id: uuid.UUID) -> MemberUpload:
        upload = await self._pending(upload_id)
        photo_id = uuid.uuid4()
        final_key = await self.storage.promote_to_final(
            event_id=upload.event_id,
            photo_id=photo_id,
            file_name=upload.filename,
            staging_storage_key=upload.storage_key,
        )
        try:
            photo = await self.photos.create_photo(
                photo_queries.CreatePhotoParams(
                    event_id=upload.event_id,
                    storage_key=final_key,
                    taken_at=None,
                    day_number=None,
                    visibility="private",
                    source="member",
                )
            )
            if photo is None:
                raise AppException.internal_error("Failed to create the photo")
            reviewed = await self.q.review_member_upload(
                upload_queries.ReviewMemberUploadParams(
                    id=upload_id,
                    status="approved",
                    reviewed_by=staff_id,
                    rejection_reason=None,
                    photo_id=photo.id,
                )
            )
            if reviewed is None:
                raise AppException.conflict("This upload was already reviewed")
        except Exception:
            await self._delete_quietly(final_key)
            raise
        await self._delete_quietly(upload.storage_key)
        # Analyse and match it like any event photo. The worker retries until
        # this transaction is committed.
        try:
            await NatsClient.js_publish(
                NatsSubjects.PHOTO_PROCESS,
                json.dumps(
                    {"photo_id": str(photo.id), "image_ref": final_key, "event_id": str(photo.event_id)}
                ).encode(),
            )
        except Exception as exc:
            logger.warning("Failed to queue member photo %s for analysis: %s", photo.id, exc)
        await self._tell(
            upload.user_id,
            "personal_upload_added",
            {"upload_id": str(upload_id), "photo_id": str(photo.id), "event_id": str(upload.event_id)},
            "Your photo was added",
            "Thanks! Your photo is now part of the event.",
        )
        return reviewed

    async def reject(self, upload_id: uuid.UUID, *, staff_id: uuid.UUID, reason: str | None) -> MemberUpload:
        upload = await self._pending(upload_id)
        reviewed = await self.q.review_member_upload(
            upload_queries.ReviewMemberUploadParams(
                id=upload_id,
                status="rejected",
                reviewed_by=staff_id,
                rejection_reason=reason,
                photo_id=None,
            )
        )
        if reviewed is None:
            raise AppException.conflict("This upload was already reviewed")
        await self._delete_quietly(upload.storage_key)
        await self._tell(
            upload.user_id,
            "personal_upload_rejected",
            {"upload_id": str(upload_id), "event_id": str(upload.event_id), "reason": reason or ""},
            "Your photo was not added",
            reason or "The team did not add your photo to the event.",
        )
        return reviewed

    async def _get(self, upload_id: uuid.UUID) -> MemberUpload:
        upload = await self.q.get_member_upload(id=upload_id)
        if upload is None:
            raise AppException.not_found("Upload not found")
        return upload

    async def _pending(self, upload_id: uuid.UUID) -> MemberUpload:
        upload = await self._get(upload_id)
        if upload.status != "pending":
            raise AppException.conflict("This upload was already reviewed")
        return upload

    async def _delete_quietly(self, key: str) -> None:
        try:
            await self.storage.delete_storage_key(key)
        except Exception as exc:
            logger.warning("Could not delete %s: %s", key, exc)

    async def _tell(
        self, user_id: uuid.UUID, kind: str, payload: dict[str, str], title: str, body: str
    ) -> None:
        if self.notifications is None:
            return
        from app.schema.internal.notification import UnifiedNotification

        try:
            await self.notifications.create_notification(
                user_id=user_id,
                type=kind,
                payload={**payload, "title": title, "body": body},
                notification=UnifiedNotification(title=title, body=body, data={"type": kind}, tokens=[]),
            )
        except Exception as exc:
            logger.warning("Failed to notify %s about upload: %s", user_id, exc)
