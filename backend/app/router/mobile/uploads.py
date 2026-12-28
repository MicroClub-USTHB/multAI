"""A member sends photos from an event they joined (issue #147)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Form, Query, UploadFile

from app.container import Container, get_container
from app.core.image_validation import build_image_payload
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user

router = APIRouter(prefix="/uploads")


def upload_item(u: object) -> dict[str, object]:
    return {
        "id": str(u.id),  # type: ignore[attr-defined]
        "event_id": str(u.event_id),  # type: ignore[attr-defined]
        "event_name": getattr(u, "event_name", None),
        "filename": u.filename,  # type: ignore[attr-defined]
        "status": u.status,  # type: ignore[attr-defined]
        "rejection_reason": u.rejection_reason,  # type: ignore[attr-defined]
        "photo_id": str(u.photo_id) if u.photo_id else None,  # type: ignore[attr-defined]
        "created_at": u.created_at.isoformat(),  # type: ignore[attr-defined]
        "reviewed_at": u.reviewed_at.isoformat() if u.reviewed_at else None,  # type: ignore[attr-defined]
    }


@router.post("", status_code=201)
async def send_photo(
    file: UploadFile,
    event_id: UUID = Form(...),
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    """One photo for an event the member joined; staff review it."""
    payload = await build_image_payload(file)
    row = await container.member_upload_service.create(
        user_id=user.user_id,
        event_id=event_id,
        data=payload.bytes,
        content_type=payload.content_type,
        filename=payload.filename,
    )
    return upload_item(row)


@router.get("")
async def my_uploads(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> list[dict[str, object]]:
    rows = await container.member_upload_service.list_mine(user.user_id, limit=limit, offset=offset)
    return [upload_item(r) for r in rows]
