import uuid
from unittest.mock import AsyncMock, patch, MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.infra.nats import NatsSubjects
from app.service.face_embedding import (
    DetectedFace,
    FaceImagePayload,
    decode_image,
)
from app.worker.photo_worker.main import AnalyzedPhoto, PhotoNotFound, PhotoWorker
from app.worker.photo_worker.schema.event import PhotoProcessEvent
from db.generated import models


@pytest.fixture
def mock_pj_querier():
    querier = AsyncMock()
    job = models.ProcessingJob(
        id=uuid.uuid4(),
        photo_id=uuid.uuid4(),
        job_type="face_detection",
        status="pending",
        attempts=0,
        created_at=None,  # type: ignore
        completed_at=None,  # type: ignore
    )
    querier.create_processing_job.return_value = job
    querier.update_processing_job_status.return_value = job
    return querier


@pytest.fixture
def mock_photo_querier():
    querier = AsyncMock()
    return querier


async def _aiter(items):
    for item in items:
        yield item


@pytest.fixture
def mock_photo_face_querier():
    """Each face of a group photo looks like a different member, weakly
    enough that each is asked to approve it."""
    querier = AsyncMock()
    querier.insert_photo_face_find_member.side_effect = lambda params: MagicMock(
        photo_face_id=uuid.uuid4(), user_id=uuid.uuid4(), distance=0.4
    )
    querier.list_members_on_photo = MagicMock(side_effect=lambda **_: _aiter([]))
    return querier


@pytest.fixture
def mock_approval_querier():
    querier = AsyncMock()
    querier.create_photo_approval.side_effect = lambda **kw: MagicMock(
        user_id=kw["user_id"], photo_id=kw["photo_id"]
    )
    return querier


@pytest.fixture
def mock_face_service():
    service = AsyncMock()
    return service


@pytest.fixture
def mock_single_face_service():
    service = AsyncMock()
    return service


@pytest.fixture
def mock_notification_service():
    service = AsyncMock()
    return service


@pytest.fixture
def photo_worker(
    mock_face_service,
    mock_single_face_service,
    mock_notification_service,
    mock_photo_face_querier,
    mock_photo_querier,
    mock_pj_querier,
    mock_approval_querier,
):
    conn = AsyncMock()
    return PhotoWorker(
        conn=conn,
        face_embedding_service=mock_face_service,
        single_face_service=mock_single_face_service,
        user_notification_service=mock_notification_service,
        photo_face_querier=mock_photo_face_querier,
        photo_querier=mock_photo_querier,
        processing_job_querier=mock_pj_querier,
        photo_approval_querier=mock_approval_querier,
    )


@pytest.fixture
def sample_event():
    return PhotoProcessEvent(photo_id=uuid.uuid4(), image_ref="minio://images/test.jpg")


def _waiting_job(photo_id: uuid.UUID) -> models.ProcessingJob:
    """The job of a photo nobody was found on at its first check."""
    return models.ProcessingJob(
        id=uuid.uuid4(),
        photo_id=photo_id,
        job_type="face_recheck",
        status="pending",
        attempts=0,
        created_at=None,  # type: ignore
        completed_at=None,  # type: ignore
    )


async def _check(worker: PhotoWorker, event: PhotoProcessEvent) -> AsyncMock:
    """Handle one message; returns what was published."""
    worker._load_image = AsyncMock(
        return_value=FaceImagePayload(
            filename="test.jpg", content_type="image/jpeg", bytes=b"data"
        )
    )
    with patch("app.worker.photo_worker.main.NatsClient.js_publish") as publish:
        await worker.handle_message(event.model_dump_json().encode("utf-8"))
    return publish


@pytest.mark.asyncio
async def test_nobody_on_the_first_check_goes_to_the_back_of_the_queue(
    photo_worker, sample_event, mock_face_service, mock_pj_querier, mock_photo_querier
):
    mock_face_service.detect_faces.return_value = []

    publish = await _check(photo_worker, sample_event)

    # Not decided yet: the photo stays pending and private.
    mock_photo_querier.update_photo_status.assert_not_called()
    mock_photo_querier.update_photo_visibility.assert_not_called()
    publish.assert_awaited_once()
    subject, message = publish.await_args.args
    assert subject == NatsSubjects.PHOTO_PROCESS
    again = PhotoProcessEvent.model_validate_json(message)
    assert (again.photo_id, again.image_ref, again.check) == (
        sample_event.photo_id,
        sample_event.image_ref,
        2,
    )
    mock_pj_querier.create_processing_job.assert_called_once_with(
        photo_id=sample_event.photo_id, job_type="face_recheck"
    )
    mock_pj_querier.update_processing_job_status.assert_not_called()


@pytest.mark.asyncio
async def test_nobody_on_the_second_check_either_makes_the_photo_public(
    photo_worker, sample_event, mock_face_service, mock_pj_querier, mock_photo_querier
):
    mock_face_service.detect_faces.return_value = []
    waiting = _waiting_job(sample_event.photo_id)
    mock_pj_querier.get_processing_job_by_photo_id.return_value = waiting

    publish = await _check(photo_worker, sample_event.model_copy(update={"check": 2}))

    mock_photo_querier.update_photo_status.assert_called_once_with(
        id=sample_event.photo_id, status="approved"
    )
    mock_photo_querier.update_photo_visibility.assert_called_once_with(
        id=sample_event.photo_id, visibility="public"
    )
    mock_pj_querier.create_processing_job.assert_not_called()
    mock_pj_querier.update_processing_job_status.assert_any_call(
        id=waiting.id, status="completed"
    )
    publish.assert_not_called()


@pytest.mark.asyncio
async def test_a_face_on_the_second_check_completes_the_waiting_job(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_single_face_service,
    mock_pj_querier,
    mock_photo_querier,
):
    face = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512)
    mock_face_service.detect_faces.return_value = [face]
    waiting = _waiting_job(sample_event.photo_id)
    mock_pj_querier.get_processing_job_by_photo_id.return_value = waiting

    await _check(photo_worker, sample_event.model_copy(update={"check": 2}))

    mock_single_face_service.process_detected_face.assert_called_once()
    mock_photo_querier.update_photo_visibility.assert_not_called()
    mock_pj_querier.create_processing_job.assert_not_called()
    mock_pj_querier.update_processing_job_status.assert_any_call(
        id=waiting.id, status="completed"
    )


@pytest.mark.asyncio
async def test_unmatched_low_confidence_face_is_flagged_for_staff_review(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_single_face_service,
    mock_photo_querier,
):
    face = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512, det_score=0.42)
    mock_face_service.detect_faces.return_value = [face]
    mock_single_face_service.process_detected_face.return_value = False

    await _check(photo_worker, sample_event.model_copy(update={"check": 2}))

    mock_photo_querier.mark_photo_low_confidence_private.assert_awaited_once_with(
        id=sample_event.photo_id
    )


@pytest.mark.asyncio
async def test_matched_low_confidence_face_is_not_flagged_for_review(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_single_face_service,
    mock_photo_querier,
):
    face = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512, det_score=0.42)
    mock_face_service.detect_faces.return_value = [face]
    mock_single_face_service.process_detected_face.return_value = True

    await _check(photo_worker, sample_event.model_copy(update={"check": 2}))

    mock_photo_querier.mark_photo_low_confidence_private.assert_not_awaited()


@pytest.mark.asyncio
async def test_unmatched_normal_confidence_face_is_not_flagged_for_review(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_single_face_service,
    mock_photo_querier,
):
    face = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512, det_score=0.82)
    mock_face_service.detect_faces.return_value = [face]
    mock_single_face_service.process_detected_face.return_value = False

    await _check(photo_worker, sample_event.model_copy(update={"check": 2}))

    mock_photo_querier.mark_photo_low_confidence_private.assert_not_awaited()


@pytest.mark.asyncio
async def test_unmatched_low_confidence_group_faces_are_flagged_for_review(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_photo_face_querier,
    mock_photo_querier,
):
    faces = [
        DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512, det_score=0.42),
        DetectedFace(bbox=(100, 100, 200, 200), embedding=[0.2] * 512, det_score=0.35),
    ]
    mock_face_service.detect_faces.return_value = faces
    mock_photo_face_querier.insert_photo_face_find_member.side_effect = None
    mock_photo_face_querier.insert_photo_face_find_member.return_value = MagicMock(
        user_id=None
    )

    await _check(photo_worker, sample_event.model_copy(update={"check": 2}))

    mock_photo_querier.mark_photo_low_confidence_private.assert_awaited_once_with(
        id=sample_event.photo_id
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(("check", "look_again"), [(1, False), (2, True)])
async def test_only_the_second_check_looks_again(
    check, look_again, sample_event, mock_face_service
):
    variants = MagicMock()
    variants.store = AsyncMock(return_value=True)
    mock_face_service.detect_faces.return_value = []
    payload = FaceImagePayload(
        filename="test.jpg", content_type="image/jpeg", bytes=b"jpeg-bytes"
    )

    await PhotoWorker.analyze(
        sample_event.model_copy(update={"check": check}).model_dump_json().encode(),
        face_service=mock_face_service,
        load_image=AsyncMock(return_value=payload),
        variant_service=variants,
    )

    mock_face_service.detect_faces.assert_awaited_once_with(
        payload, look_again=look_again, second_look_only=look_again
    )
    # The smaller copies were stored by the first check.
    assert variants.store.await_count == (1 if check == 1 else 0)


@pytest.mark.asyncio
@pytest.mark.parametrize(("check", "needed"), [(1, False), (2, True)])
async def test_a_photo_waiting_for_its_second_check(check, needed):
    photos, jobs = AsyncMock(), AsyncMock()
    photos.get_photo_by_id.return_value = MagicMock()
    jobs.get_processing_job_by_photo_id.return_value = _waiting_job(uuid.uuid4())

    assert (
        await PhotoWorker.still_needs_analysis(
            uuid.uuid4(),
            check=check,
            photo_querier=photos,
            processing_job_querier=jobs,
        )
        is needed
    )


@pytest.mark.asyncio
async def test_handle_message_success_single_face(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_single_face_service,
    mock_pj_querier,
):
    photo_worker._load_image = AsyncMock(
        return_value=FaceImagePayload(
            filename="test.jpg", content_type="image/jpeg", bytes=b"data"
        )
    )
    face = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512)
    mock_face_service.detect_faces.return_value = [face]

    with patch("app.worker.photo_worker.main.NatsClient.js_publish") as mock_publish:
        await photo_worker.handle_message(
            sample_event.model_dump_json().encode("utf-8")
        )

        mock_pj_querier.update_processing_job_status.assert_any_call(
            id=mock_pj_querier.create_processing_job.return_value.id, status="completed"
        )
        mock_single_face_service.process_detected_face.assert_called_once()
        # Only the audit event — cleanup is no longer scheduled by photo_worker.
        assert mock_publish.call_count == 1
        # Found at the first check: checked once.
        mock_pj_querier.create_processing_job.assert_called_once_with(
            photo_id=sample_event.photo_id, job_type="face_detection"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [SQLAlchemyError("DB down"), MemoryError("OOM")])
async def test_matching_error_makes_persist_raise_and_never_completes(
    photo_worker,
    sample_event,
    mock_single_face_service,
    mock_pj_querier,
    error,
):
    face = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512)
    mock_single_face_service.process_detected_face.side_effect = error

    with pytest.raises(type(error)):
        await photo_worker.persist(AnalyzedPhoto(event=sample_event, faces=[face]))

    statuses = [
        call.kwargs.get("status")
        for call in mock_pj_querier.update_processing_job_status.call_args_list
    ]
    assert "completed" not in statuses


@pytest.mark.asyncio
async def test_handle_message_success_group_face(
    photo_worker,
    sample_event,
    mock_face_service,
    mock_photo_face_querier,
    mock_notification_service,
    mock_pj_querier,
):
    photo_worker._load_image = AsyncMock(
        return_value=FaceImagePayload(
            filename="test.jpg", content_type="image/jpeg", bytes=b"data"
        )
    )
    face1 = DetectedFace(bbox=(0, 0, 100, 100), embedding=[0.1] * 512)
    face2 = DetectedFace(bbox=(100, 100, 200, 200), embedding=[0.2] * 512)
    mock_face_service.detect_faces.return_value = [face1, face2]

    with patch("app.worker.photo_worker.main.NatsClient.js_publish"):
        await photo_worker.handle_message(
            sample_event.model_dump_json().encode("utf-8")
        )

        mock_pj_querier.update_processing_job_status.assert_any_call(
            id=mock_pj_querier.create_processing_job.return_value.id, status="completed"
        )
        assert mock_photo_face_querier.insert_photo_face_find_member.call_count == 2
        assert mock_notification_service.create_notification.call_count == 2


@pytest.mark.asyncio
async def test_handle_message_fails_on_minio_load(
    photo_worker, sample_event, mock_pj_querier
):
    photo_worker._load_image = AsyncMock(side_effect=Exception("MinIO error"))
    with pytest.raises(Exception, match="MinIO error"):
        await photo_worker.handle_message(
            sample_event.model_dump_json().encode("utf-8")
        )
    assert "failed" not in [
        call.kwargs.get("status")
        for call in mock_pj_querier.update_processing_job_status.call_args_list
    ]


@pytest.mark.asyncio
async def test_handle_message_fails_on_ai_detection(
    photo_worker, sample_event, mock_face_service, mock_pj_querier
):
    photo_worker._load_image = AsyncMock(
        return_value=FaceImagePayload(
            filename="test.jpg", content_type="image/jpeg", bytes=b"data"
        )
    )
    mock_face_service.detect_faces.side_effect = Exception("InsightFace out of memory")
    with pytest.raises(Exception, match="InsightFace out of memory"):
        await photo_worker.handle_message(
            sample_event.model_dump_json().encode("utf-8")
        )
    assert "failed" not in [
        call.kwargs.get("status")
        for call in mock_pj_querier.update_processing_job_status.call_args_list
    ]


@pytest.mark.asyncio
async def test_minio_retry_logic(photo_worker):
    with (
        patch("app.worker.photo_worker.main.Bucket.get") as mock_bucket_get,
        patch("app.worker.photo_worker.main.settings") as mock_settings,
        patch("app.worker.photo_worker.main.asyncio.sleep") as mock_sleep,
    ):
        mock_settings.MINIO_RETRY_ATTEMPTS = 3
        mock_settings.MINIO_RETRY_BASE_SECONDS = 0
        mock_bucket_get.side_effect = [
            Exception("Network error"),
            Exception("Timeout"),
            (b"image_data", "test.jpg", "image/jpeg"),
        ]

        payload = await photo_worker._load_image("minio://images/test.jpg")

        assert payload["bytes"] == b"image_data"
        assert mock_bucket_get.call_count == 3
        assert mock_sleep.call_count == 2


def _job(status: str) -> MagicMock:
    return MagicMock(status=status)


@pytest.mark.asyncio
async def test_a_photo_not_found_is_retried_not_dropped() -> None:
    # An approval publishes before its transaction commits: the photo is not
    # visible yet, and dropping the message would lose its analysis for good.
    photos, jobs = AsyncMock(), AsyncMock()
    photos.get_photo_by_id.return_value = None

    with pytest.raises(PhotoNotFound):
        await PhotoWorker.still_needs_analysis(
            uuid.uuid4(), photo_querier=photos, processing_job_querier=jobs
        )
    jobs.get_processing_job_by_photo_id.assert_not_awaited()


@pytest.mark.asyncio
async def test_an_already_analysed_photo_is_skipped() -> None:
    photos, jobs = AsyncMock(), AsyncMock()
    photos.get_photo_by_id.return_value = MagicMock()
    jobs.get_processing_job_by_photo_id.return_value = _job("completed")

    assert not await PhotoWorker.still_needs_analysis(
        uuid.uuid4(), photo_querier=photos, processing_job_querier=jobs
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("job", [None, _job("failed")])
async def test_a_photo_not_analysed_yet_is_processed(job: MagicMock | None) -> None:
    photos, jobs = AsyncMock(), AsyncMock()
    photos.get_photo_by_id.return_value = MagicMock()
    jobs.get_processing_job_by_photo_id.return_value = job

    assert await PhotoWorker.still_needs_analysis(
        uuid.uuid4(), photo_querier=photos, processing_job_querier=jobs
    )


@pytest.mark.asyncio
async def test_analyse_stores_the_smaller_copies_of_the_photo(
    sample_event, mock_face_service
):
    variants = MagicMock()
    variants.store = AsyncMock(return_value=True)
    mock_face_service.detect_faces.return_value = []
    load_image = AsyncMock(
        return_value=FaceImagePayload(
            filename="test.jpg", content_type="image/jpeg", bytes=b"jpeg-bytes"
        )
    )

    analyzed = await PhotoWorker.analyze(
        sample_event.model_dump_json().encode(),
        face_service=mock_face_service,
        load_image=load_image,
        variant_service=variants,
    )

    assert analyzed is not None
    variants.store.assert_awaited_once_with(sample_event.photo_id, b"jpeg-bytes")


@pytest.mark.asyncio
async def test_a_file_that_is_not_an_image_leaves_a_failed_job_and_stays_hidden(
    photo_worker, sample_event, mock_face_service, mock_pj_querier, mock_photo_querier
):
    # What the real service raises on bytes it cannot decode.
    mock_face_service.detect_faces.side_effect = lambda *_, **__: decode_image(
        FaceImagePayload(
            filename="test.jpg", content_type="image/jpeg", bytes=b"not an image"
        )
    )

    publish = await _check(photo_worker, sample_event)

    update = mock_pj_querier.update_processing_job_status.call_args
    assert update.kwargs["status"] == "failed"
    mock_photo_querier.update_photo_status.assert_not_called()
    mock_photo_querier.update_photo_visibility.assert_not_called()
    publish.assert_not_called()


def _photo(photo_id: uuid.UUID, uploaded_by: uuid.UUID | None) -> MagicMock:
    photo = MagicMock()
    photo.id = photo_id
    photo.event_id = uuid.uuid4()
    photo.uploaded_by = uploaded_by
    return photo


def _staff_querier(*ids: uuid.UUID) -> MagicMock:
    querier = MagicMock()

    async def reviewers():
        for staff_id in ids:
            yield staff_id

    querier.list_reviewer_ids = reviewers
    return querier


@pytest.mark.asyncio
async def test_give_up_marks_job_failed_and_notifies_uploader_and_leads(
    sample_event, mock_photo_querier, mock_pj_querier
):
    uploader, lead = uuid.uuid4(), uuid.uuid4()
    mock_photo_querier.get_photo_by_id.return_value = _photo(
        sample_event.photo_id, uploader
    )
    mock_pj_querier.get_processing_job_by_photo_id.return_value = None
    notifications = AsyncMock()
    dlq = AsyncMock()

    await PhotoWorker.record_give_up(
        sample_event,
        SQLAlchemyError("DB down"),
        photo_querier=mock_photo_querier,
        processing_job_querier=mock_pj_querier,
        staff_user_querier=_staff_querier(lead, uploader),
        staff_notifications_service=notifications,
        dlq_querier=dlq,
        attempts=10,
    )

    job = mock_pj_querier.create_processing_job.return_value
    mock_pj_querier.update_processing_job_status.assert_awaited_once_with(
        id=job.id, status="failed"
    )
    notified = [
        c.kwargs["staff_user_id"]
        for c in notifications.create_notification.call_args_list
    ]
    assert notified == [uploader, lead]
    payload = notifications.create_notification.call_args.kwargs["payload"]
    assert payload["photo_id"] == str(sample_event.photo_id)
    assert payload["title"]
    assert payload["photo_failure_id"] == str(dlq.upsert_open_photo_dlq.return_value.id)
    entry = dlq.upsert_open_photo_dlq.call_args.args[0]
    assert entry.photo_id == sample_event.photo_id
    assert entry.attempts == 10
    assert entry.payload["photo_id"] == str(sample_event.photo_id)


@pytest.mark.asyncio
async def test_give_up_on_a_deleted_photo_does_nothing(
    sample_event, mock_photo_querier, mock_pj_querier
):
    mock_photo_querier.get_photo_by_id.return_value = None
    notifications = AsyncMock()
    dlq = AsyncMock()

    await PhotoWorker.record_give_up(
        sample_event,
        PhotoNotFound(sample_event.photo_id),
        photo_querier=mock_photo_querier,
        processing_job_querier=mock_pj_querier,
        staff_user_querier=_staff_querier(uuid.uuid4()),
        staff_notifications_service=notifications,
        dlq_querier=dlq,
    )

    mock_pj_querier.update_processing_job_status.assert_not_awaited()
    dlq.upsert_open_photo_dlq.assert_not_awaited()
    notifications.create_notification.assert_not_awaited()
