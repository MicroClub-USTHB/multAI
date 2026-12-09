"""Staff review of the photos members send (issue #147). Team leads decide,
like for staff upload requests."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.container import Container, get_container
from app.deps.cookie_auth import get_current_staff_user, require_multi_team_lead_staff
from app.router.mobile.uploads import upload_item
from db.generated import models

router = APIRouter(prefix="/member-uploads", tags=["member uploads"])


class RejectBody(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


@router.get("")
async def list_member_uploads(
    status: Literal["pending", "approved", "rejected"] = Query(default="pending"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    staff: models.StaffUser = Depends(get_current_staff_user),
    container: Container = Depends(get_container),
) -> list[dict[str, object]]:
    rows = await container.member_upload_service.list_for_review(status=status, limit=limit, offset=offset)
    return [
        {**upload_item(r), "user_email": r.user_email, "user_name": r.user_name}
        for r in rows
    ]


@router.get("/{upload_id}/preview")
async def preview_member_upload(
    upload_id: UUID,
    staff: models.StaffUser = Depends(get_current_staff_user),
    container: Container = Depends(get_container),
) -> Response:
    data, filename, content_type = await container.member_upload_service.preview(upload_id)
    return Response(
        content=data,
        media_type=content_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"', "Cache-Control": "private, no-store"},
    )


@router.post("/{upload_id}/approve")
async def approve_member_upload(
    upload_id: UUID,
    staff: models.StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    return upload_item(await container.member_upload_service.approve(upload_id, staff_id=staff.id))


@router.post("/{upload_id}/reject")
async def reject_member_upload(
    upload_id: UUID,
    body: RejectBody,
    staff: models.StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    return upload_item(
        await container.member_upload_service.reject(upload_id, staff_id=staff.id, reason=body.reason)
    )
