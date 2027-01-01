from collections.abc import Sequence
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from app.container import Container, get_container
from app.core.exceptions import AppException
from app.core.http_cache import STAFF_PHOTO_CACHE_CONTROL
from app.core.logger import logger
from app.deps.cookie_auth import get_current_staff_user, require_multi_team_lead_staff
from app.infra.minio import IMAGES_BUCKET_NAME, Bucket
from app.router.photo_image import photo_image_response
from app.schema.response.face_box import FaceBox
from app.service.photo_variants import PhotoSize
from db.generated.models import StaffUser
from db.generated.photos import (
    ListEventPhotosForStaffRow,
    ListEventPhotosNeedingReviewRow,
)

router = APIRouter(prefix="/events")


class EventPhotoItem(BaseModel):
    id: UUID
    visibility: str
    status: str
    face_count: int
    faces: list[FaceBox]
    # Times face detection has looked at the photo: 2 means nobody was found
    # the first time and it went round the queue again.
    checks: int
    # A second look found only doubtful faces and none matched: staff decides.
    needs_look: bool
    day_number: int | None
    taken_at: str | None
    created_at: str


class EventPhotosResponse(BaseModel):
    total: int
    needs_look_total: int
    items: list[EventPhotoItem]


class LowConfidencePhotoReviewRequest(BaseModel):
    decision: Literal["publish", "keep_private"]


@router.get("/{event_id}/photos", response_model=EventPhotosResponse)
async def list_event_photos(
    event_id: UUID,
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    needs_look: bool = False,
    _staff: StaffUser = Depends(get_current_staff_user),
    container: Container = Depends(get_container),
) -> EventPhotosResponse:
    """Every photo of an event, newest first, or only those needing a look."""
    needs_look_total = (
        await container.photo_querier.count_event_photos_needing_review(
            event_id=event_id
        )
        or 0
    )
    total: int
    photos: Sequence[ListEventPhotosForStaffRow | ListEventPhotosNeedingReviewRow]
    if needs_look:
        total = needs_look_total
        photos = [
            p
            async for p in container.photo_querier.list_event_photos_needing_review(
                event_id=event_id, limit=limit, offset=offset
            )
        ]
    else:
        total = (
            await container.photo_querier.count_event_photos_for_staff(
                event_id=event_id
            )
            or 0
        )
        photos = [
            p
            async for p in container.photo_querier.list_event_photos_for_staff(
                event_id=event_id, limit=limit, offset=offset
            )
        ]
    faces = await container.face_box_service.for_staff([p.id for p in photos])
    items = [
        EventPhotoItem(
            id=p.id,
            visibility=p.visibility,
            status=str(getattr(p.status, "value", p.status)),
            face_count=p.face_count,
            faces=faces.get(p.id, []),
            checks=p.checks,
            needs_look=bool(
                p.low_confidence_faces and p.low_confidence_reviewed_at is None
            ),
            day_number=p.day_number,
            taken_at=p.taken_at.isoformat() if p.taken_at else None,
            created_at=p.created_at.isoformat(),
        )
        for p in photos
    ]
    return EventPhotosResponse(
        total=total, needs_look_total=needs_look_total, items=items
    )


@router.post("/{event_id}/photos/{photo_id}/low-confidence-review")
async def review_low_confidence_photo(
    event_id: UUID,
    photo_id: UUID,
    body: LowConfidencePhotoReviewRequest,
    _staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    """Publish a doubtful photo to everyone in its event, or keep it private
    for good. Team leads decide, like for every other review."""
    photo = await container.photo_querier.get_photo_by_id(id=photo_id)
    if photo is None or photo.event_id != event_id:
        raise AppException.not_found("Photo not found")

    visibility = "public" if body.decision == "publish" else "private"
    reviewed = await container.photo_querier.resolve_low_confidence_photo_review(
        photo_id=photo_id,
        event_id=event_id,
        visibility=visibility,
    )
    if reviewed is None:
        raise AppException.conflict("This photo is no longer waiting for review")

    logger.info(
        "low_confidence_photo_reviewed event_id=%s photo_id=%s decision=%s",
        event_id,
        photo_id,
        body.decision,
    )
    return {"photo_id": str(photo_id), "visibility": visibility}


@router.get("/{event_id}/photos/{photo_id}/image")
async def get_event_photo_image(
    event_id: UUID,
    photo_id: UUID,
    request: Request,
    size: Annotated[
        PhotoSize,
        Query(description="thumb (grids), medium (one photo) or original (download)."),
    ] = PhotoSize.ORIGINAL,
    _staff: StaffUser = Depends(get_current_staff_user),
    container: Container = Depends(get_container),
) -> Response:
    photo = await container.photo_querier.get_photo_by_id(id=photo_id)
    if photo is None or photo.event_id != event_id:
        raise AppException.not_found("Photo not found")
    return await photo_image_response(
        request=request,
        photo_id=photo.id,
        storage_key=photo.storage_key,
        size=size,
        cache_control=STAFF_PHOTO_CACHE_CONTROL,
        open_variant=lambda s: container.photo_variant_service.open(photo.id, s),
        open_original=lambda: Bucket(IMAGES_BUCKET_NAME, "").open(photo.storage_key),
    )
