from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.container import Container, get_container
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user
from app.schema.request.mobile.notifications import MarkUserNotificationsReadRequest
from app.schema.response.mobile.notifications import (
    NotificationCounts,
    UserNotificationListResponse,
)

APPROVAL_TYPES = {"photo_approval"}
UPLOAD_TYPES = {"personal_upload_added", "personal_upload_rejected"}


router = APIRouter(prefix="/notifications")


@router.get("", response_model=UserNotificationListResponse)
async def get_all_notifications(
    filter: Literal["all", "unread", "approvals", "uploads"] = Query(default="all"),
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
) -> UserNotificationListResponse:
    """Newest first. `filter` and `counts` feed the PWA tabs (issue #146)."""
    notifications = await container.user_notifications_service.get_all_notifications(
        user_id=current_user.user_id,
    )
    counts = NotificationCounts(
        all=len(notifications),
        unread=sum(1 for n in notifications if n.read_at is None),
        approvals=sum(1 for n in notifications if n.type in APPROVAL_TYPES),
        uploads=sum(1 for n in notifications if n.type in UPLOAD_TYPES),
    )
    if filter == "unread":
        notifications = [n for n in notifications if n.read_at is None]
    elif filter == "approvals":
        notifications = [n for n in notifications if n.type in APPROVAL_TYPES]
    elif filter == "uploads":
        notifications = [n for n in notifications if n.type in UPLOAD_TYPES]
    response = UserNotificationListResponse.from_models(notifications)
    response.counts = counts
    return response


@router.post("/read-all")
async def mark_all_as_read(
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
) -> dict[str, int]:
    """Every unread notification, however many (the list route returns them
    all, but /read takes at most 100 ids)."""
    marked = await container.user_notifications_service.mark_all_read(
        user_id=current_user.user_id
    )
    return {"marked": marked}


@router.post("/read", response_model=UserNotificationListResponse)
async def mark_as_read(
    req: MarkUserNotificationsReadRequest,
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
) -> UserNotificationListResponse:
    notifications = (
        await container.user_notifications_service.mark_notifications_as_read(
            notification_ids=req.notification_ids,
            user_id=current_user.user_id,
        )
    )
    return UserNotificationListResponse.from_models(notifications)
