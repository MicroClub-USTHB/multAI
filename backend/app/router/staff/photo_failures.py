from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.container import Container, get_container
from app.deps.cookie_auth import require_multi_team_lead_staff
from app.schema.response.staff.photo_failures import (
    PhotoFailureDecision,
    PhotoFailureItem,
    PhotoFailuresPage,
)
from db.generated.models import StaffUser

router = APIRouter(prefix="/photo-failures")


@router.get("", response_model=PhotoFailuresPage)
async def list_photo_failures(
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> PhotoFailuresPage:
    """Photos that failed every face-matching retry and still need a decision."""
    items, total = await container.photo_failures_service.list_open(
        limit=limit, offset=offset
    )
    return PhotoFailuresPage(
        items=[PhotoFailureItem.model_validate(item) for item in items], total=total
    )


@router.post("/{failure_id}/retry", response_model=PhotoFailureDecision)
async def retry_photo_failure(
    failure_id: UUID,
    staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> PhotoFailureDecision:
    """Send the photo back into the face-matching queue."""
    return PhotoFailureDecision.model_validate(
        await container.photo_failures_service.retry(failure_id, staff_id=staff.id)
    )


@router.post("/{failure_id}/remove", response_model=PhotoFailureDecision)
async def remove_photo_failure(
    failure_id: UUID,
    staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> PhotoFailureDecision:
    """Delete the photo for good. Cannot be undone."""
    return PhotoFailureDecision.model_validate(
        await container.photo_failures_service.remove(failure_id, staff_id=staff.id)
    )
