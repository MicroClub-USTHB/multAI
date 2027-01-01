from __future__ import annotations

import asyncio
import json
import uuid
from typing import TYPE_CHECKING
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.container import Container
from app.core.config import settings
from app.deps.ai_deps import get_face_embedding_service
from app.core.constant import MINIO_URL_PREFIX
from app.core.logger import logger
from app.core.schema import wait_for_schema
from app.core.vector import vector_literal
from app.infra.database import engine
from app.infra.minio import Bucket, IMAGES_BUCKET_NAME, init_minio_client
from app.infra.nats import NatsClient, NatsSubjects
from app.infra.redis import RedisClient
from app.schema.internal.notification import NotificationPriority, UnifiedNotification
from app.schema.internal.single_face_match import BBoxPayload
from app.service.face_embedding import (
    STANDARD_DETECTION_THRESHOLD,
    DetectedFace,
    FaceEmbeddingService,
    FaceImagePayload,
    UndecodableImage,
)
from app.service.face_match import SingleFaceMatchService
from app.service.photo_variants import PhotoVariantService
from app.service.single_member_photo import goes_straight_to_member
from app.service.user_notification import UserNotificationService
from app.worker.photo_worker.schema.event import PhotoProcessEvent
from app.worker.photo_worker.settings import settings as worker_settings
from db.generated import models
from db.generated import photo_faces as photo_face_queries
from db.generated import photos as photo_queries
from db.generated import processing_jobs as processing_job_queries
from db.generated import staff_user as staff_user_queries
from db.generated import photo_processing_dlq as photo_dlq_queries
from db.generated import photo_approvals as photo_approval_queries
from db.generated.photo_faces import InsertPhotoFaceFindMemberParams

if TYPE_CHECKING:
    from app.service.photo_approval import PhotoApprovalService
    from app.service.staff_notifications import StaffNotificationsService
    from app.service.user_preferences import UserPreferencesService


# One processing job per photo. Its type says how often the photo was checked:
# a photo nobody is found on waits in a face_recheck job for its second check.
FIRST_CHECK_JOB = "face_detection"
RECHECK_JOB = "face_recheck"
PROCESSING_FAILED_NOTIFICATION = "photo_processing_failed"


class PhotoApprovalDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class PhotoNotFound(Exception):
    """The photo of a message is not visible (yet): retry the message."""

    def __init__(self, photo_id: uuid.UUID) -> None:
        super().__init__(f"Photo {photo_id} not found (not committed yet, or deleted)")


@dataclass(frozen=True)
class AnalyzedPhoto:
    event: PhotoProcessEvent
    faces: list[DetectedFace]
    # Only doubtful detections (the second look keeps scores down to 0.3).
    # Do not flag until after matching: a low-confidence face can still belong
    # to an event member, in which case the photo must not go to staff review.
    low_confidence_only: bool = False
    # The file is not an image, so there was nothing to look at.
    unreadable: bool = False


class PhotoWorker:
    def __init__(
        self,
        conn: AsyncConnection,
        face_embedding_service: FaceEmbeddingService,
        single_face_service: SingleFaceMatchService,
        user_notification_service: UserNotificationService,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        processing_job_querier: processing_job_queries.AsyncQuerier | None = None,
        preferences_service: "UserPreferencesService | None" = None,
        approval_service: "PhotoApprovalService | None" = None,
        photo_approval_querier: photo_approval_queries.AsyncQuerier | None = None,
    ) -> None:
        self._approval_querier = (
            photo_approval_querier or photo_approval_queries.AsyncQuerier(conn)
        )
        self._preferences = preferences_service
        self._approval_service = approval_service
        self._conn = conn
        self._face_service = face_embedding_service
        self._single_face_service = single_face_service
        self._notification_service = user_notification_service
        self._photo_face_querier = photo_face_querier
        self._photo_querier = photo_querier
        self._pj_querier = processing_job_querier

    async def handle_message(self, data: bytes) -> None:
        analyzed = await self.analyze(
            data, face_service=self._face_service, load_image=self._load_image
        )
        if analyzed is not None:
            await self.persist(analyzed)

    @staticmethod
    async def still_needs_analysis(
        photo_id: uuid.UUID,
        *,
        check: int = 1,
        photo_querier: photo_queries.AsyncQuerier,
        processing_job_querier: processing_job_queries.AsyncQuerier,
    ) -> bool:
        """False when this check of the photo was already done and this is a
        redelivery.

        A photo that cannot be found raises PhotoNotFound, so the message is
        retried later instead of dropped: it is usually one whose approval
        has not committed yet (a large import publishes while its
        transaction is still open). One that was really deleted is given up
        on after the retries."""
        if await photo_querier.get_photo_by_id(id=photo_id) is None:
            raise PhotoNotFound(photo_id)
        job = await processing_job_querier.get_processing_job_by_photo_id(
            photo_id=photo_id
        )
        if job is None:
            return True
        if job.status == models.ProcessingJobStatus.COMPLETED:
            logger.info("Photo %s was already analysed, skipping", photo_id)
            return False
        if check == 1 and job.job_type == RECHECK_JOB:
            logger.info("Photo %s is waiting for its second check", photo_id)
            return False
        return True

    @staticmethod
    async def record_give_up(
        event: PhotoProcessEvent,
        exc: Exception,
        *,
        photo_querier: photo_queries.AsyncQuerier,
        processing_job_querier: processing_job_queries.AsyncQuerier,
        staff_user_querier: staff_user_queries.AsyncQuerier,
        staff_notifications_service: StaffNotificationsService,
        dlq_querier: photo_dlq_queries.AsyncQuerier,
        payload: dict[str, object] | None = None,
        attempts: int = 1,
    ) -> None:
        """Make a photo that failed every retry visible to the multi team.

        Each failed attempt rolled its transaction back, job row included, so
        without this the photo stays pending with nothing saying why. Runs in
        a transaction of its own: marks the job failed, keeps the photo in the
        dead-letter queue until a team lead retries or removes it, and tells
        the uploader and the team leads."""
        photo = await photo_querier.get_photo_by_id(id=event.photo_id)
        if photo is None:
            # Deleted meanwhile: nobody is waiting for it.
            return
        job = await processing_job_querier.get_processing_job_by_photo_id(
            photo_id=event.photo_id
        )
        if job is None or job.status == models.ProcessingJobStatus.COMPLETED:
            job = await processing_job_querier.create_processing_job(
                photo_id=event.photo_id,
                job_type=RECHECK_JOB if event.check > 1 else FIRST_CHECK_JOB,
            )
        if job is not None:
            await processing_job_querier.update_processing_job_status(
                id=job.id, status="failed"
            )

        error = f"{type(exc).__name__}: {exc}"[:500]
        entry = await dlq_querier.upsert_open_photo_dlq(
            photo_dlq_queries.UpsertOpenPhotoDlqParams(
                photo_id=event.photo_id,
                event_id=photo.event_id,
                payload=payload or event.model_dump(mode="json"),
                error=error,
                attempts=attempts,
            )
        )

        recipients: list[uuid.UUID] = []
        if photo.uploaded_by is not None:
            recipients.append(photo.uploaded_by)
        async for staff_id in staff_user_querier.list_reviewer_ids():
            if staff_id not in recipients:
                recipients.append(staff_id)
        for staff_id in recipients:
            await staff_notifications_service.create_notification(
                staff_user_id=staff_id,
                type=PROCESSING_FAILED_NOTIFICATION,
                payload={
                    "title": "Photo could not be processed",
                    "message": (
                        "Face matching kept failing for this photo, so no "
                        "member received it. Retry or remove it on the Requests page."
                    ),
                    "photo_failure_id": str(entry.id) if entry else None,
                    "photo_id": str(event.photo_id),
                    "event_id": str(photo.event_id),
                    "error": error,
                },
            )
        logger.error(
            "Photo %s failed every retry; job marked failed, %d staff notified",
            event.photo_id,
            len(recipients),
        )

    @classmethod
    async def analyze(
        cls,
        data: bytes,
        *,
        face_service: FaceEmbeddingService,
        load_image: Callable[[str], Awaitable[FaceImagePayload]] | None = None,
        variant_service: PhotoVariantService | None = None,
    ) -> AnalyzedPhoto | None:
        """Download the photo, run face detection and store its smaller
        copies. Touches no database, so run_worker calls it before opening a
        transaction: a pooled connection is no longer held idle through
        seconds of inference."""
        event = cls._parse_event(data)
        if event is None:
            return None
        payload = await (load_image or cls._load_image)(event.image_ref)
        try:
            faces = await face_service.detect_faces(
                payload,
                look_again=event.check > 1,
                second_look_only=event.check > 1,
            )
        except UndecodableImage:
            return AnalyzedPhoto(event=event, faces=[], unreadable=True)
        low_confidence_only = bool(faces) and all(
            face.det_score < STANDARD_DETECTION_THRESHOLD for face in faces
        )
        if variant_service is not None and event.check == 1:
            # Before persist: once matched, the photo shows up in galleries,
            # which ask for the thumbnail.
            await variant_service.store(event.photo_id, payload["bytes"])
        return AnalyzedPhoto(
            event=event,
            faces=faces,
            low_confidence_only=low_confidence_only,
        )

    async def persist(self, analyzed: AnalyzedPhoto) -> None:
        # The transaction is owned by run_worker, which opens a fresh
        # engine.begin() per message. DB errors are allowed to propagate so that
        # transaction rolls back cleanly instead of being committed half-applied.
        event, faces = analyzed.event, analyzed.faces
        if analyzed.unreadable:
            # Left pending and private; the failed job says why.
            logger.warning("Photo %s is not a readable image", event.photo_id)
            await self._update_job(await self._job_for(event), "failed")
            return
        if not faces and event.check == 1:
            await self._queue_recheck(event)
            return

        job = await self._job_for(event)
        await self._update_job(job, "running")

        if not faces:
            logger.info(
                "photo_published_no_faces event_id=%s photo_id=%s",
                event.event_id,
                event.photo_id,
            )
            await self._photo_querier.update_photo_status(
                id=event.photo_id, status="approved"
            )
            await self._photo_querier.update_photo_visibility(
                id=event.photo_id, visibility="public"
            )
            await self._update_job(job, "completed")
            return

        if len(faces) == 1:
            matched = await self._handle_single_face(event, faces[0])
        else:
            matched = await self._handle_group_photo(event, faces)

        if analyzed.low_confidence_only and matched is False:
            await self._photo_querier.mark_photo_low_confidence_private(
                id=event.photo_id
            )
            logger.info(
                "low_confidence_faces_unmatched event_id=%s photo_id=%s face_count=%d",
                event.event_id,
                event.photo_id,
                len(faces),
            )
        elif matched:
            await self._photo_querier.clear_photo_low_confidence(id=event.photo_id)

        await self._update_job(job, "completed")
        await self._publish_audit(event, len(faces))

    async def _handle_single_face(
        self, event: PhotoProcessEvent, face: DetectedFace
    ) -> bool | None:
        from app.schema.internal.single_face_match import SingleFaceMatchJob

        bbox = self._bbox_of(face)

        job = SingleFaceMatchJob(
            photo_id=event.photo_id,
            face_index=0,
            image_ref=event.image_ref,
            bbox=bbox,
            faces_detected=1,
        )

        try:
            return await self._single_face_service.process_detected_face(
                job, face.embedding, bbox
            )
        except Exception as exc:
            logger.exception(
                "Single face match failed for photo %s: %s", event.photo_id, exc
            )
            raise

    async def _handle_group_photo(
        self, event: PhotoProcessEvent, faces: list[DetectedFace]
    ) -> bool:
        logger.info(
            "Processing group photo %s with %d faces", event.photo_id, len(faces)
        )

        # The member each face looks most like; a member who looks like
        # several faces keeps the closest one.
        closest: dict[uuid.UUID, tuple[uuid.UUID, float, DetectedFace]] = {}
        for face_index, face in enumerate(faces):
            row = await self._photo_face_querier.insert_photo_face_find_member(
                InsertPhotoFaceFindMemberParams(
                    photo_id=event.photo_id,
                    face_index=face_index,
                    embedding=vector_literal(face.embedding),
                    bbox=self._bbox_of(face).model_dump_json(exclude_none=True),
                    max_distance=worker_settings.similarity_threshold,
                )
            )
            if row is None or row.user_id is None:
                logger.info(
                    "No match for face %d in photo %s", face_index, event.photo_id
                )
                continue
            known = closest.get(row.user_id)
            if known is None or row.distance < known[1]:
                closest[row.user_id] = (row.photo_face_id, row.distance, face)

        if not closest:
            logger.info(
                "No users matched in group photo %s, leaving as pending", event.photo_id
            )
            return False

        # Members already on it: the photo may be analysed twice.
        on_photo = {
            user_id
            async for user_id in self._photo_face_querier.list_members_on_photo(
                photo_id=event.photo_id
            )
        }
        if len(closest) == 1 and await self._give_to_single_member(
            event, faces, closest, on_photo
        ):
            return True
        await self._ask_members(
            event, [u for u in closest if u not in on_photo], bool(on_photo)
        )
        return True

    async def _give_to_single_member(
        self,
        event: PhotoProcessEvent,
        faces: list[DetectedFace],
        closest: dict[uuid.UUID, tuple[uuid.UUID, float, DetectedFace]],
        on_photo: set[uuid.UUID],
    ) -> bool:
        """The only member recognised gets the photo like a photo of them
        alone, when single_member_photo says so. False: ask them instead."""
        ((user_id, (photo_face_id, distance, face)),) = closest.items()
        if on_photo == {user_id}:
            # Already theirs (or already asked) from a previous analysis.
            return True
        straight = goes_straight_to_member(
            distance=distance,
            member_face_area=_detected_area(face),
            face_areas=[_detected_area(f) for f in faces],
            other_members_on_photo=len(on_photo - {user_id}),
        )
        logger.info(
            "single_member_decision photo_id=%s user_id=%s distance=%.4f "
            "face_share=%s decision=%s",
            event.photo_id,
            user_id,
            distance,
            _face_share(face, faces),
            "own" if straight else "approval",
        )
        if not straight:
            return False
        await self._photo_face_querier.create_face_match(
            photo_face_id=photo_face_id, user_id=user_id, confidence=distance
        )
        await self._photo_querier.update_photo_status(
            id=event.photo_id, status="approved"
        )
        try:
            await self._notification_service.create_notification(
                user_id=user_id,
                type="face_match",
                payload={"photo_id": str(event.photo_id)},
            )
        except SQLAlchemyError:
            raise
        except Exception as exc:
            logger.warning(
                "Failed to notify user %s for photo %s: %s",
                user_id,
                event.photo_id,
                exc,
            )
        return True

    async def _ask_members(
        self,
        event: PhotoProcessEvent,
        user_ids: list[uuid.UUID],
        others_on_photo: bool,
    ) -> None:
        """Ask each member to approve the photo, as for any group photo."""
        # Issue #145: members who auto-approve group photos; decided once every
        # approval of the photo exists, so the photo can go out at once.
        auto_approvers: list[uuid.UUID] = []
        asked = 0
        for user_id in user_ids:
            approval = await self._approval_querier.create_photo_approval(
                photo_id=event.photo_id,
                user_id=user_id,
                decision=PhotoApprovalDecision.PENDING.value,
            )
            if approval is None:
                continue
            asked += 1

            if self._preferences is not None and self._approval_service is not None:
                prefs = await self._preferences.get(approval.user_id)
                if prefs.auto_approve_group_photos:
                    auto_approvers.append(approval.user_id)
                    continue

            try:
                await self._notification_service.create_notification(
                    user_id=approval.user_id,
                    type="photo_approval",
                    payload={"photo_id": str(approval.photo_id)},
                    notification=UnifiedNotification(
                        title="You were found in a photo",
                        body="Tap to review and approve or reject",
                        data={
                            "photo_id": str(approval.photo_id),
                            "type": "photo_approval",
                        },
                        tokens=[],
                        priority=NotificationPriority.NORMAL,
                    ),
                )
                logger.info(
                    "Notified user %s for group photo %s",
                    approval.user_id,
                    approval.photo_id,
                )
            except Exception as exc:
                logger.warning(
                    "Failed to notify user %s for photo %s: %s",
                    approval.user_id,
                    event.photo_id,
                    exc,
                )

        if asked and others_on_photo:
            # Someone already had it: hidden again until the new member
            # answers, like any group photo.
            await self._photo_querier.update_photo_status(
                id=event.photo_id, status="pending"
            )

        for user_id in auto_approvers:
            try:
                await self._approval_service.decide(  # type: ignore[union-attr]
                    photo_id=event.photo_id, user_id=user_id, decision="approved"
                )
                logger.info(
                    "Auto-approved group photo %s for user %s", event.photo_id, user_id
                )
            except Exception as exc:
                logger.warning(
                    "Auto-approve failed for user %s on photo %s: %s",
                    user_id,
                    event.photo_id,
                    exc,
                )

    @staticmethod
    def _bbox_of(face: DetectedFace) -> BBoxPayload:
        return BBoxPayload(
            x1=float(face.bbox[0]),
            y1=float(face.bbox[1]),
            x2=float(face.bbox[2]),
            y2=float(face.bbox[3]),
            image_width=face.image_width,
            image_height=face.image_height,
        )

    async def _queue_recheck(self, event: PhotoProcessEvent) -> None:
        """Nobody found: put the photo at the back of the queue for a second,
        closer look, and leave it undecided (pending, private) until then."""
        logger.info(
            "No faces detected in photo %s, queued for a second check", event.photo_id
        )
        if self._pj_querier is not None:
            await self._pj_querier.create_processing_job(
                photo_id=event.photo_id, job_type=RECHECK_JOB
            )
        # Published before the commit, which is safe: the worker takes one
        # message at a time, so it reads this one only afterwards.
        again = event.model_copy(update={"check": 2})
        await NatsClient.js_publish(
            NatsSubjects.PHOTO_PROCESS, again.model_dump_json().encode("utf-8")
        )

    async def _job_for(self, event: PhotoProcessEvent) -> models.ProcessingJob | None:
        """The job this check completes: the waiting one on a second check."""
        if self._pj_querier is None:
            return None
        job_type = FIRST_CHECK_JOB
        if event.check > 1:
            job_type = RECHECK_JOB
            waiting = await self._pj_querier.get_processing_job_by_photo_id(
                photo_id=event.photo_id
            )
            if waiting is not None and waiting.job_type == RECHECK_JOB:
                return waiting
        return await self._pj_querier.create_processing_job(
            photo_id=event.photo_id, job_type=job_type
        )

    async def _update_job(self, job: models.ProcessingJob | None, status: str) -> None:
        if job is None or self._pj_querier is None:
            return
        await self._pj_querier.update_processing_job_status(id=job.id, status=status)

    @staticmethod
    async def _publish_audit(event: PhotoProcessEvent, faces_count: int) -> None:
        from app.core.constant import AuditEventType
        from app.worker.audit.schema.audit import AuditEventMessage

        msg = AuditEventMessage(
            event_type=AuditEventType.PHOTO_PROCESSED,
            metadata={"photo_id": str(event.photo_id), "faces_count": faces_count},
        )
        try:
            await NatsClient.js_publish(
                NatsSubjects.AUDIT_EVENT, msg.model_dump_json().encode("utf-8")
            )
        except Exception as exc:
            logger.warning(
                "Failed to publish audit for photo %s: %s", event.photo_id, exc
            )

    @staticmethod
    def _parse_event(raw_data: bytes) -> PhotoProcessEvent | None:
        try:
            return PhotoProcessEvent.model_validate_json(raw_data)
        except Exception as exc:
            logger.warning("Failed to parse photo process event: %s", exc)
            return None

    @classmethod
    async def _load_image(cls, image_ref: str) -> FaceImagePayload:
        bucket_name, object_name = cls._parse_minio_ref(image_ref)
        bucket = Bucket(bucket_name, "")

        last_exc: Exception | None = None
        for attempt in range(1, settings.MINIO_RETRY_ATTEMPTS + 1):
            try:
                data, filename, content_type = await bucket.get(object_name)
                return FaceImagePayload(
                    filename=filename,
                    content_type=content_type,
                    bytes=data,
                )
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "MinIO fetch failed for %s (attempt %s/%s): %s",
                    object_name,
                    attempt,
                    settings.MINIO_RETRY_ATTEMPTS,
                    exc,
                )
                if attempt < settings.MINIO_RETRY_ATTEMPTS:
                    await asyncio.sleep(settings.MINIO_RETRY_BASE_SECONDS * attempt)

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _parse_minio_ref(image_ref: str) -> tuple[str, str]:
        if image_ref.startswith(MINIO_URL_PREFIX):
            raw = image_ref[len(MINIO_URL_PREFIX) :]
            parts = raw.split("/", 1)
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValueError("Invalid MinIO image_ref format")
            return parts[0], parts[1]
        return IMAGES_BUCKET_NAME, image_ref


async def run_worker() -> None:
    await init_minio_client(
        minio_host=settings.MINIO_HOST,
        minio_port=settings.MINIO_API_PORT,
        minio_root_user=settings.MINIO_ROOT_USER,
        minio_root_password=settings.MINIO_ROOT_PASSWORD,
    )
    RedisClient.init(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD,
    )

    # Load the embedding model once; it is a process-wide singleton.
    face_service = get_face_embedding_service()
    # The worker always analyses photos, so pay the load here, not per request.
    face_service.prepare()
    variant_service = PhotoVariantService()

    async def handle(data: bytes) -> None:
        # Fresh connection and transaction per message. engine.begin() commits on
        # success and rolls back on any error, so a failed message can never leave
        # a half-applied or aborted transaction behind for the next one. With
        # pool_pre_ping the connection is also revalidated on checkout, so a
        # Postgres restart is recovered automatically. Errors are logged here so a
        # single bad message does not tear down the subscription.
        event = PhotoWorker._parse_event(data)
        if event is None:
            return
        # Checked before the seconds of inference, on a connection of its own
        # so none is held idle meanwhile.
        async with engine.connect() as conn:
            if not await PhotoWorker.still_needs_analysis(
                event.photo_id,
                check=event.check,
                photo_querier=photo_queries.AsyncQuerier(conn),
                processing_job_querier=processing_job_queries.AsyncQuerier(conn),
            ):
                return
        analyzed = await PhotoWorker.analyze(
            data, face_service=face_service, variant_service=variant_service
        )
        if analyzed is None:
            return
        async with engine.begin() as conn:
            container = Container(conn)
            single_face_service = SingleFaceMatchService(
                conn=conn,
                photo_face_querier=container.photo_face_querier,
                photo_querier=container.photo_querier,
                user_match_service=container.auth_service,
                user_notification_service=container.user_notifications_service,
            )
            worker = PhotoWorker(
                conn=conn,
                face_embedding_service=container.face_embedding_service,
                single_face_service=single_face_service,
                user_notification_service=container.user_notifications_service,
                photo_face_querier=container.photo_face_querier,
                photo_querier=container.photo_querier,
                processing_job_querier=container.processing_job_querier,
                preferences_service=container.user_preferences_service,
                approval_service=container.photo_approval_service,
            )
            await worker.persist(analyzed)

    # The API applies migrations on start and Watchtower can recreate this
    # worker before that finishes: wait briefly so the first messages do not
    # hit a schema that is still migrating.
    async def give_up(data: bytes, exc: Exception, attempts: int) -> None:
        event = PhotoWorker._parse_event(data)
        if event is None:
            return
        try:
            payload = json.loads(data)
        except ValueError:
            payload = None
        async with engine.begin() as conn:
            container = Container(conn)
            await PhotoWorker.record_give_up(
                event,
                exc,
                photo_querier=container.photo_querier,
                processing_job_querier=container.processing_job_querier,
                staff_user_querier=container.staff_user_querier,
                staff_notifications_service=container.staff_notifications_service,
                dlq_querier=container.photo_dlq_querier,
                payload=payload,
                attempts=attempts,
            )

    await wait_for_schema()
    await NatsClient.js_subscribe(
        subject=NatsSubjects.PHOTO_PROCESS,
        callback=handle,
        stream_name=worker_settings.stream_name,
        durable_name=worker_settings.durable_name,
        max_ack_pending=worker_settings.max_in_flight,
        ack_wait_seconds=worker_settings.ack_wait_seconds,
        max_deliver=worker_settings.max_deliver,
        on_give_up=give_up,
    )

    logger.info(
        "PhotoWorker subscribed on %s; waiting for jobs",
        NatsSubjects.PHOTO_PROCESS.value,
    )
    try:
        await asyncio.Event().wait()
    finally:
        await _close_minio()
        await NatsClient.close()


async def _close_minio() -> None:
    client = getattr(Bucket, "client", None)
    if client is None:
        return
    close_session = getattr(client, "close_session", None)
    if close_session is None:
        return
    try:
        await close_session()
    except Exception:
        pass


if __name__ == "__main__":
    asyncio.run(run_worker())


def _detected_area(face: DetectedFace) -> float | None:
    x1, y1, x2, y2 = (float(v) for v in face.bbox[:4])
    if x2 <= x1 or y2 <= y1:
        return None
    return (x2 - x1) * (y2 - y1)


def _face_share(face: DetectedFace, faces: list[DetectedFace]) -> str:
    """The face's area as a share of the largest face, for the logs."""
    area = _detected_area(face)
    largest = max((a for a in map(_detected_area, faces) if a is not None), default=None)
    if area is None or not largest:
        return "n/a"
    return f"{area / largest:.2f}"
