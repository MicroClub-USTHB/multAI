from collections.abc import Sequence
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from app.container import Container, get_container
from app.core.http_cache import MEMBER_PHOTO_CACHE_CONTROL
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user
from app.deps.rate_limit import RateLimiter
from app.router.photo_image import photo_image_response
from app.service.photo_variants import PhotoSize

router = APIRouter(prefix="/photos")


async def _photo_items(
    photos: Sequence[Any],
    *,
    user_id: UUID,
    container: Container,
) -> list[dict[str, object]]:
    """The photos as sent to the member who is listing them: each says where
    its faces are and which one is theirs."""
    faces = await container.face_box_service.for_member(
        user_id=user_id, photo_ids=[p.id for p in photos]
    )
    favorites = await container.user_collections_service.favorite_ids(
        user_id, [p.id for p in photos]
    )
    linked = await container.not_me_service.linked_photo_ids(
        user_id=user_id, photo_ids=[p.id for p in photos]
    )
    return [
        {
            "id": str(p.id),
            "event_id": str(p.event_id),
            "visibility": p.visibility,
            "status": str(p.status),
            "taken_at": p.taken_at.isoformat() if p.taken_at else None,
            "day_number": p.day_number,
            "created_at": p.created_at.isoformat(),
            "face_count": p.face_count,
            "faces": [box.model_dump() for box in faces.get(p.id, [])],
            "is_favorite": p.id in favorites,
            # The matching gave it to them: they can say it is not them.
            "linked_to_me": p.id in linked,
        }
        for p in photos
    ]


@router.get("", dependencies=[Depends(RateLimiter(requests=20, window=60))])
async def list_my_photos(
    event_id: UUID | None = Query(default=None),
    sort: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> list[dict[str, object]]:
    photos = await container.user_photo_service.list_photos(
        user_id=current_user.user_id,
        event_id=event_id,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return await _photo_items(
        photos, user_id=current_user.user_id, container=container
    )


@router.get("/event/{event_id}")
async def list_event_photos(
    event_id: UUID,
    sort: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    photos = await container.user_photo_service.list_event_photos(
        user_id=current_user.user_id,
        event_id=event_id,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    total = await container.user_photo_service.count_event_photos(
        user_id=current_user.user_id,
        event_id=event_id,
    )
    return {
        "total": total,
        "items": await _photo_items(
            photos, user_id=current_user.user_id, container=container
        ),
    }


@router.get("/{photo_id}/image")
async def get_photo_image(
    photo_id: UUID,
    request: Request,
    size: Annotated[
        PhotoSize,
        Query(description="thumb (grids), medium (one photo) or original (download)."),
    ] = PhotoSize.ORIGINAL,
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> Response:
    photos = container.user_photo_service
    # Access is checked on every request, cached copy or not.
    photo = await photos.get_viewable_photo(
        user_id=current_user.user_id, photo_id=photo_id
    )
    return await photo_image_response(
        request=request,
        photo_id=photo.id,
        storage_key=photo.storage_key,
        size=size,
        cache_control=MEMBER_PHOTO_CACHE_CONTROL,
        read_variant=lambda s: container.photo_variant_service.read(photo.id, s),
        read_original=lambda: photos.read_photo(photo),
    )


@router.post(
    "/{photo_id}/not-me",
    dependencies=[Depends(RateLimiter(requests=30, window=60))],
)
async def report_not_me(
    photo_id: UUID,
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    """The member says they are not on this photo. It leaves their photos (the
    others on it keep it) and is never given to them again."""
    result = await container.not_me_service.report(
        user_id=current_user.user_id, photo_id=photo_id
    )
    return {"message": "Removed from your photos", "kind": result.kind}
