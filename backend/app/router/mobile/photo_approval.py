from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.container import Container, get_container
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user
from app.schema.request.mobile.photo_approval import (
    BulkPhotoApprovalRequest,
    PhotoApprovalRequest,
)

router = APIRouter(prefix="/photos")


@router.get("/approvals")
async def list_my_approvals(
    status: Literal["pending", "approved", "rejected"] | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> list[dict[str, object]]:
    approvals = [
        a
        async for a in container.photo_approval_querier.list_approvals_by_user_and_status(
            user_id=current_user.user_id,
            limit=limit,
            offset=offset,
            status=status,
        )
    ]
    faces = await container.face_box_service.for_member(
        user_id=current_user.user_id, photo_ids=[a.photo_id for a in approvals]
    )
    return [
        {
            "id": str(a.id),
            "photo_id": str(a.photo_id),
            "decision": a.decision,
            "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            "faces": [box.model_dump() for box in faces.get(a.photo_id, [])],
        }
        for a in approvals
    ]


@router.post("/approvals/decision")
async def decide_many_photo_approvals(
    req: BulkPhotoApprovalRequest,
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, object]:
    """Issue #146: "Approve all". Returns the status of each photo."""
    results = await container.photo_approval_service.decide_many(
        user_id=current_user.user_id,
        decision=req.decision,
        photo_ids=req.photo_ids,
        event_id=req.event_id,
    )
    return {"results": results}


@router.post("/{photo_id}/decision")
async def decide_photo_approval(
    photo_id: UUID,
    req: PhotoApprovalRequest,
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    if req.decision == "rejected" and req.reason == "not_me":
        # Not a request to remove the photo for everyone: only this member
        # leaves it, and the others keep it.
        await container.not_me_service.report(
            user_id=current_user.user_id, photo_id=photo_id
        )
        return {"message": "Removed from your photos", "photo_status": "not_me"}
    photo_status = await container.photo_approval_service.decide(
        photo_id=photo_id,
        user_id=current_user.user_id,
        decision=req.decision,
        reason=req.reason,
        note=req.note,
    )
    return {"message": "Decision recorded", "photo_status": photo_status}
