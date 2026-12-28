import time
import uuid
from collections.abc import AsyncIterator
from typing import Annotated, List

import pillow_heif  # type: ignore[import-untyped]
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image
from pydantic import BaseModel

from app.container import Container, get_container
from app.core.constant import (
    ENROLL_IN_PROGRESS_TTL_SECONDS,
    AuditEventType,
    ENROLL_RATE_LIMIT_MAX,
    ENROLL_RATE_LIMIT_WINDOW,
    MAX_ENROLL_IMAGES,
    MAX_IMAGE_SIZE,
    MAX_IMAGE_DIM,
    MIN_ENROLL_IMAGES,
    MIN_IMAGE_DIM,
)
from app.core.exceptions import AppException
from app.core.image_validation import build_image_payload
from app.core.logger import logger
from app.deps.token_auth import MobileUserSchema, get_current_mobile_user
from app.service.face_embedding import FaceImagePayload
from app.service.past_photo_match import match_past_photos


pillow_heif.register_heif_opener()


Image.MAX_IMAGE_PIXELS = MAX_IMAGE_DIM * MAX_IMAGE_DIM


class EnrollmentResponse(BaseModel):
    id: uuid.UUID

    model_config = {"from_attributes": True}


router = APIRouter()


async def _build_face_image_payload(file: UploadFile) -> FaceImagePayload:
    payload = await build_image_payload(file)
    return FaceImagePayload(
        filename=payload.filename,
        content_type=payload.content_type,
        bytes=payload.bytes,
    )


async def _record_enrollment_audit(
    *,
    container: Container,
    user_id: uuid.UUID,
    image_count: int,
    outcome: str,
    duration_ms: int,
    error_category: str | None = None,
    endpoint: str = "enroll",
) -> None:
    metadata: dict[str, object] = {
        "endpoint": endpoint,
        "image_count": image_count,
        "outcome": outcome,
        "duration_ms": duration_ms,
    }
    if error_category is not None:
        metadata["error_category"] = error_category

    try:
        await container.audit_service.create_record(
            event_type=AuditEventType.FACE_ENROLLMENT_ATTEMPT,
            user_id=user_id,
            metadata=metadata,
        )
    except Exception as exc:
        logger.warning(
            "Failed to publish enrollment audit for user %s: %s", user_id, exc
        )


def _enrollment_lock_key(user_id: uuid.UUID) -> str:
    return f"enroll:in_progress:{user_id}"


async def _release_enrollment_lock(
    *,
    container: Container,
    lock_key: str,
    lock_value: str,
) -> None:
    try:
        if await container.redis.get(lock_key) == lock_value:
            await container.redis.delete(lock_key)
    except Exception as exc:
        logger.warning("Failed to release enrollment lock %s: %s", lock_key, exc)


@router.post("/enroll", response_model=EnrollmentResponse)
async def enroll_face(
    files: Annotated[
        List[UploadFile],
        File(
            description=(
                f"Between {MIN_ENROLL_IMAGES} and {MAX_ENROLL_IMAGES} face images "
                f"(JPEG, PNG, HEIC, or HEIF). "
                f"Each file must be under {MAX_IMAGE_SIZE // (1024 * 1024)} MB "
                f"and at least {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM} px."
            ),
        ),
    ],
    container: Container = Depends(get_container),
    user: MobileUserSchema = Depends(get_current_mobile_user),
) -> EnrollmentResponse:
    """First enrolment: refused if the member already has a face."""
    return await _enroll(files, container, user, retake=False)


@router.post("/enroll/retake", response_model=EnrollmentResponse)
async def retake_face(
    files: Annotated[
        List[UploadFile],
        File(
            description=(
                f"Between {MIN_ENROLL_IMAGES} and {MAX_ENROLL_IMAGES} face images "
                f"(JPEG, PNG, HEIC, or HEIF). "
                f"Each file must be under {MAX_IMAGE_SIZE // (1024 * 1024)} MB "
                f"and at least {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM} px."
            ),
        ),
    ],
    container: Container = Depends(get_container),
    user: MobileUserSchema = Depends(get_current_mobile_user),
) -> EnrollmentResponse:
    """Replaces the member's face with new photos, for when the first ones did
    not recognise them well. The photos the old face was matched to on its own
    are let go and the new face is matched again; decisions they already made
    on group photos are kept."""
    return await _enroll(files, container, user, retake=True)


@router.delete("/enroll")
async def remove_face(
    container: Container = Depends(get_container),
    user: MobileUserSchema = Depends(get_current_mobile_user),
) -> dict[str, str]:
    """The member removes their face and keeps their account: nothing finds
    them in photos any more until they enroll again."""
    try:
        enrolling = await container.redis.exists(_enrollment_lock_key(user.user_id))
    except Exception:
        enrolling = False  # Redis down: as for the enrolment itself.
    if enrolling:
        # It would put a face back just after this removed it.
        raise AppException.conflict(
            "Your face is being saved. Please wait for it to finish."
        )
    await container.account_deletion_service.delete_face(user.user_id)
    return {"detail": "Face removed"}


class PhotoCheckResponse(BaseModel):
    ok: bool
    reason: str | None = None


@router.post("/enroll/check", response_model=PhotoCheckResponse)
async def check_enroll_photo(
    file: UploadFile,
    container: Container = Depends(get_container),
    user: MobileUserSchema = Depends(get_current_mobile_user),
) -> PhotoCheckResponse:
    """Issue #148: checks one face photo before enrolment (Front / Left / Right
    in the PWA). Nothing is stored. `reason` is one of no_face, multiple_faces,
    face_too_small, too_dark, blurry."""
    await container.auth_service.check_rate_limit(
        redis=container.redis,
        key=f"rate:enroll-check:{user.user_id}",
        max_requests=30,
        window_seconds=60,
    )
    payload = await _build_face_image_payload(file)
    result = await container.face_embedding_service.check_enrollment_photo(payload)
    return PhotoCheckResponse(ok=result.ok, reason=result.reason)


async def _enroll(
    files: List[UploadFile],
    container: Container,
    user: MobileUserSchema,
    *,
    retake: bool,
) -> EnrollmentResponse:
    start_time = time.perf_counter()
    endpoint = "enroll_retake" if retake else "enroll"
    image_count = len(files)
    lock_key: str | None = None
    lock_value: str | None = None
    lock_acquired = False

    async def image_payloads() -> AsyncIterator[FaceImagePayload]:
        for file in files:
            yield await _build_face_image_payload(file)

    try:
        await container.auth_service.check_rate_limit(
            redis=container.redis,
            key=f"rate:enroll:{user.user_id}",
            max_requests=ENROLL_RATE_LIMIT_MAX,
            window_seconds=ENROLL_RATE_LIMIT_WINDOW,
        )

        if not (MIN_ENROLL_IMAGES <= image_count <= MAX_ENROLL_IMAGES):
            raise AppException.bad_request(
                f"You must upload between {MIN_ENROLL_IMAGES} and "
                f"{MAX_ENROLL_IMAGES} images for enrollment."
            )

        lock_key = _enrollment_lock_key(user.user_id)
        lock_value = str(uuid.uuid4())
        try:
            lock_acquired = await container.redis.set(
                lock_key,
                lock_value,
                expire=ENROLL_IN_PROGRESS_TTL_SECONDS,
                nx=True,
            )
        except Exception as exc:
            logger.warning(
                "enroll: redis unavailable, failing open (no duplicate-submission lock) for user %s: %s",
                user.user_id,
                exc,
            )
            lock_acquired = True
        if not lock_acquired:
            raise AppException.conflict(
                "Enrollment already in progress. Please wait for it to finish."
            )

        updated_user = await container.auth_service.add_embbed_user(
            user.user_id,
            image_payloads(),
            replace=retake,
        )
        if retake:
            # In the same transaction as the new face: if this fails, the old
            # face and its photos stay as they were.
            await container.past_photo_match_service.forget_user(user.user_id)
        # The photos analysed before they enrolled, in the events they joined.
        await match_past_photos(
            container.conn, container.past_photo_match_service, user.user_id
        )
        await _record_enrollment_audit(
            container=container,
            user_id=user.user_id,
            image_count=image_count,
            outcome="success",
            duration_ms=int((time.perf_counter() - start_time) * 1000),
            endpoint=endpoint,
        )
        return EnrollmentResponse.model_validate(updated_user)
    except HTTPException as exc:
        await _record_enrollment_audit(
            container=container,
            user_id=user.user_id,
            image_count=image_count,
            outcome="failure",
            duration_ms=int((time.perf_counter() - start_time) * 1000),
            error_category=f"http_{exc.status_code}",
            endpoint=endpoint,
        )
        raise
    except Exception as e:
        await _record_enrollment_audit(
            container=container,
            user_id=user.user_id,
            image_count=image_count,
            outcome="failure",
            duration_ms=int((time.perf_counter() - start_time) * 1000),
            error_category="unexpected_error",
            endpoint=endpoint,
        )
        raise AppException.internal_error(
            "Enrollment failed due to an internal error"
        ) from e
    finally:
        if lock_acquired and lock_key is not None and lock_value is not None:
            await _release_enrollment_lock(
                container=container,
                lock_key=lock_key,
                lock_value=lock_value,
            )
