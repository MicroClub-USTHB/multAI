from typing import Any
import uuid

from app.core.exceptions import AppException
from app.core.logger import logger
from app.schema.internal.notification import UnifiedNotification
from app.worker.notification.notification_queue import NotificationQueue
from app.schema.response.web.event import event_logo_url
from app.service.user_preferences import UserPreferencesService, wants_push
from db.generated import devices as device_queries
from db.generated import events as event_queries
from db.generated import notifications as notification_queries
from db.generated import photos as photo_queries
from db.generated.models import Notification


class UserNotificationService:
    def __init__(
        self,
        notification_querier: notification_queries.AsyncQuerier,
        notification_queue: NotificationQueue,
        device_querier: device_queries.AsyncQuerier | None = None,
        preferences_service: UserPreferencesService | None = None,
        photo_querier: photo_queries.AsyncQuerier | None = None,
        event_querier: event_queries.AsyncQuerier | None = None,
    ) -> None:
        self.notification_querier = notification_querier
        self._notification_queue = notification_queue
        self._device_querier = device_querier
        self._preferences = preferences_service
        self._photo_querier = photo_querier
        self._event_querier = event_querier

    async def _with_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Issue #146: name the event a photo notification is about, so the app
        can show its logo and \"Event: ...\" without another request."""
        if "event_id" in payload or not payload.get("photo_id"):
            return payload
        if self._photo_querier is None or self._event_querier is None:
            return payload
        try:
            photo = await self._photo_querier.get_photo_by_id(id=uuid.UUID(str(payload["photo_id"])))
            if photo is None:
                return payload
            event = await self._event_querier.get_event_by_id(id=photo.event_id)
        except Exception as exc:  # enrichment is a nicety, never a failure
            logger.warning("Could not add the event to a notification: %s", exc)
            return payload
        if event is None:
            return {**payload, "event_id": str(photo.event_id)}
        return {
            **payload,
            "event_id": str(event.id),
            "event_name": event.name,
            "event_logo_url": event_logo_url(event.id, event.logo_key),
            "event_logo_color": event.logo_color,
        }

    async def _resolve_tokens(self, user_id: uuid.UUID) -> list[str]:
        if self._device_querier is None:
            return []
        tokens: list[str] = []
        async for device in self._device_querier.list_user_devices(user_id=user_id):
            if device.is_active and not device.is_invalid_token and device.push_token:
                tokens.append(device.push_token)
        return tokens

    async def create_notification(
        self,
        *,
        user_id: uuid.UUID,
        type: str,
        payload: dict[str, Any],
        notification: UnifiedNotification | None = None,
    ) -> Notification:
        payload = await self._with_event(payload)
        notification_record = await self.notification_querier.create_notification(
            user_id=user_id,
            type=type,
            payload=payload,
        )
        if notification_record is None:
            raise AppException.internal_error("Failed to create user notification")

        # Issue #145: the member's switches decide the push; the in-app
        # notification is always kept.
        if notification is not None and self._preferences is not None:
            prefs = await self._preferences.get(user_id)
            if not wants_push(prefs, type):
                logger.info("Push %s off for user %s", type, user_id)
                notification = None

        if notification is not None:
            if not notification.tokens:
                tokens = await self._resolve_tokens(user_id)
                if tokens:
                    notification = notification.model_copy(update={"tokens": tokens})
                else:
                    logger.info(
                        "No active push tokens for user %s, skipping push", user_id
                    )
                    return notification_record
            await self._notification_queue.enqueue_notification(notification)

        return notification_record

    async def get_all_notifications(
        self,
        *,
        user_id: uuid.UUID,
    ) -> list[Notification]:
        notifications: list[Notification] = []
        async for (
            notification
        ) in self.notification_querier.list_notifications_by_user_id(user_id=user_id):
            notifications.append(notification)
        return notifications

    async def mark_notifications_as_read(
        self,
        *,
        notification_ids: list[uuid.UUID],
        user_id: uuid.UUID,
    ) -> list[Notification]:
        notifications: list[Notification] = []
        seen_notification_ids: set[uuid.UUID] = set()
        for notification_id in notification_ids:
            if notification_id in seen_notification_ids:
                continue
            seen_notification_ids.add(notification_id)
            notification = await self.notification_querier.mark_notification_as_read(
                id=notification_id,
                user_id=user_id,
            )
            # Already read (another tab, the app, a decision) or not theirs:
            # nothing to do, and it must not undo the others in the list.
            if notification is not None:
                notifications.append(notification)
        return notifications

    async def mark_all_read(self, *, user_id: uuid.UUID) -> int:
        """Every unread notification of the member, however many. Returns how
        many were marked."""
        return await self.notification_querier.mark_all_notifications_read(
            user_id=user_id
        )

    async def mark_photo_approval_read(
        self, *, user_id: uuid.UUID, photo_id: uuid.UUID
    ) -> int:
        """The member decided the photo: its "photo approval" notification has
        nothing left to ask, and neither has the summary sent when they joined
        the event ("you appear in N group photos") once nothing else waits."""
        marked = await self.notification_querier.mark_photo_approval_notifications_read(
            user_id=user_id, photo_id=str(photo_id)
        )
        return marked + (
            await self.notification_querier.mark_approval_summary_notifications_read(
                user_id=user_id
            )
        )
