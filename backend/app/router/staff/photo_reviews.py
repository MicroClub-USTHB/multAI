"""Group photos someone in them asked to remove. The whole team sees the requests;
team leads decide, like for upload requests."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from app.container import Container, get_container
from app.deps.cookie_auth import get_current_staff_user, require_multi_team_lead_staff
from app.schema.request.mobile.photo_approval import RemovalReason
from db.generated.models import StaffUser

router = APIRouter(prefix="/photo-reviews")

ReviewStatus = Literal["pending", "approved", "rejected"]


class RemovalRequest(BaseModel):
    name: str | None
    email: str | None
    # None: sent from an app that does not ask for a reason.
    reason: RemovalReason | None
    note: str | None


class PhotoReviewItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    photo_id: UUID
    event_id: UUID
    event_name: str
    status: ReviewStatus
    requests: list[RemovalRequest]
    reviewed_by_email: str | None
    reviewed_at: datetime | None
    created_at: datetime
    # Of the members asked about the photo. Only meaningful while pending.
    people: int
    accepted: int
    refused: int


class PhotoReviewsResponse(BaseModel):
    total: int
    items: list[PhotoReviewItem]


class PhotoReviewDecision(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    photo_id: UUID
    status: ReviewStatus


@router.get("", response_model=PhotoReviewsResponse)
async def list_photo_reviews(
    status: ReviewStatus = Query(default="pending"),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _staff: StaffUser = Depends(get_current_staff_user),
    container: Container = Depends(get_container),
) -> PhotoReviewsResponse:
    total, items = await container.photo_approval_service.list_reviews(
        status=status, limit=limit, offset=offset
    )
    return PhotoReviewsResponse(
        total=total, items=[PhotoReviewItem.model_validate(r) for r in items]
    )


@router.post("/{review_id}/publish", response_model=PhotoReviewDecision)
async def publish_photo(
    review_id: UUID,
    staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> PhotoReviewDecision:
    """Refuse the removal request and publish the photo."""
    return PhotoReviewDecision.model_validate(
        await container.photo_approval_service.publish_reviewed(
            review_id, staff_id=staff.id
        )
    )


@router.post("/{review_id}/remove", response_model=PhotoReviewDecision)
async def remove_photo(
    review_id: UUID,
    staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> PhotoReviewDecision:
    """Accept the removal request: delete the photo for everyone in it.
    Cannot be undone."""
    return PhotoReviewDecision.model_validate(
        await container.photo_approval_service.remove_reviewed(
            review_id, staff_id=staff.id
        )
    )
