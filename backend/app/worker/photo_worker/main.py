from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncConnection

from app.container import Container
from app.core.config import settings
from app.deps.ai_deps import get_face_embedding_service
from app.core.constant import MINIO_URL_PREFIX
from app.core.logger import logger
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
)
from app.service.face_match import SingleFaceMatchService
from app.service.photo_variants import PhotoVariantService
from app.service.user_notification import UserNotificationService
from app.worker.photo_worker.schema.event import PhotoProcessEvent
from app.worker.photo_worker.settings import settings as worker_settings
from db.generated import models
from db.generated import photo_faces as photo_face_queries
from db.generated import photos as photo_queries
from db.generated import processing_jobs as processing_job_queries
from db.generated.photo_faces import InsertPhotoFaceWithApprovalParams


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
    low_confidence_only: bool = False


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
    ) -> None:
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
        photo_querier: photo_queries.AsyncQuerier,
        processing_job_querier: processing_job_queries.AsyncQuerier,
    ) -> bool:
        """False when the photo was already analysed and this is a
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
        if job is not None and job.status == models.ProcessingJobStatus.COMPLETED:
            logger.info("Photo %s was already analysed, skipping", photo_id)
            return False
        return True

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
        faces = await face_service.detect_faces(payload)
        low_confidence_only = bool(faces) and all(
            face.det_score < STANDARD_DETECTION_THRESHOLD for face in faces
        )
        if variant_service is not None:
            # Before persist: once matched, the photo shows up in galleries,
            # which ask for the thumbnail.
            await variant_service.store(event.photo_id, payload["bytes"])
        return AnalyzedPhoto(
            event=event, faces=faces, low_confidence_only=low_confidence_only
        )

    async def persist(self, analyzed: AnalyzedPhoto) -> None:
        # The transaction is owned by run_worker, which opens a fresh
        # engine.begin() per message. DB errors are allowed to propagate so that
        # transaction rolls back cleanly instead of being committed half-applied.
        event, faces = analyzed.event, analyzed.faces
        job = await self._create_job(event)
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

        if analyzed.low_confidence_only and not matched:
            await self._photo_querier.mark_photo_low_confidence_private(
                id=event.photo_id
            )
            logger.info(
                "low_confidence_faces_unmatched event_id=%s photo_id=%s face_count=%d",
                event.event_id,
                event.photo_id,
                len(faces),
            )

        await self._update_job(job, "completed")
        await self._publish_audit(event, len(faces))

    async def _handle_single_face(
        self, event: PhotoProcessEvent, face: DetectedFace
    ) -> bool:
        from app.schema.internal.single_face_match import SingleFaceMatchJob

        bbox = self._bbox_of(face)

        job = SingleFaceMatchJob(
            photo_id=event.photo_id,
            face_index=0,
            image_ref=event.image_ref,
            bbox=bbox,
            faces_detected=1,
        )

        return await self._single_face_service.process_detected_face(
            job, face.embedding, bbox
        )

    async def _handle_group_photo(
        self, event: PhotoProcessEvent, faces: list[DetectedFace]
    ) -> bool:
        logger.info(
            "Processing group photo %s with %d faces", event.photo_id, len(faces)
        )

        approvals_created = 0

        for face_index, face in enumerate(faces):
            bbox_json = self._bbox_of(face).model_dump_json(exclude_none=True)

            embedding_literal = "[" + ", ".join(str(x) for x in face.embedding) + "]"

            approval = await self._photo_face_querier.insert_photo_face_with_approval(
                InsertPhotoFaceWithApprovalParams(
                    photo_id=event.photo_id,
                    face_index=face_index,
                    column_3=embedding_literal,
                    face_embedding=worker_settings.similarity_threshold,
                    bbox=bbox_json,
                    decision=PhotoApprovalDecision.PENDING.value,
                )
            )

            if approval is None:
                logger.info(
                    "No match for face %d in photo %s", face_index, event.photo_id
                )
                continue

            approvals_created += 1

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

        if approvals_created == 0:
            logger.info(
                "No users matched in group photo %s, leaving as pending", event.photo_id
            )
        return approvals_created > 0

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

    async def _create_job(
        self, event: PhotoProcessEvent
    ) -> models.ProcessingJob | None:
        if self._pj_querier is None:
            return None
        return await self._pj_querier.create_processing_job(
            photo_id=event.photo_id,
            job_type="face_detection",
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
            )
            await worker.persist(analyzed)

    await NatsClient.js_subscribe(
        subject=NatsSubjects.PHOTO_PROCESS,
        callback=handle,
        stream_name=worker_settings.stream_name,
        durable_name=worker_settings.durable_name,
        max_ack_pending=worker_settings.max_in_flight,
        ack_wait_seconds=worker_settings.ack_wait_seconds,
        max_deliver=worker_settings.max_deliver,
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
