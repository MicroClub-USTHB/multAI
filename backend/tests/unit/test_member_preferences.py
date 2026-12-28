"""Issues #145 and #146: push switches, event on notifications, bulk decisions."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock
from typing import Any

from app.service.photo_approval import PhotoApprovalService
from app.service.user_notification import UserNotificationService
from app.service.user_preferences import Preferences, wants_push


def test_all_notifications_off_silences_every_push() -> None:
    prefs = Preferences(notify_all=False)
    assert not wants_push(prefs, "face_match")
    assert not wants_push(prefs, "event_invite")


def test_each_switch_covers_its_types() -> None:
    prefs = Preferences(notify_new_pictures=False, notify_needs_approval=False)
    assert not wants_push(prefs, "face_match")
    assert not wants_push(prefs, "photo_approval")
    assert wants_push(prefs, "photo_fully_approved")
    assert wants_push(prefs, "event_invite")  # no switch of its own


class Store:
    def __init__(self) -> None:
        self.created: list[dict[str, Any]] = []

    async def create_notification(self, **kw: Any) -> Any:
        self.created.append(kw)
        return SimpleNamespace(**kw)


class Queue:
    def __init__(self) -> None:
        self.sent: list[Any] = []

    async def enqueue_notification(self, n: Any) -> None:
        self.sent.append(n)


class Prefs:
    def __init__(self, prefs: Preferences) -> None:
        self.prefs = prefs

    async def get(self, user_id: uuid.UUID) -> Preferences:
        return self.prefs


EVENT_ID = uuid.uuid4()


class Photos:
    async def get_photo_by_id(self, *, id: uuid.UUID) -> Any:
        return SimpleNamespace(id=id, event_id=EVENT_ID)


class Events:
    async def get_event_by_id(self, *, id: uuid.UUID) -> Any:
        return SimpleNamespace(id=id, name="Hackathon", logo_key="k", logo_color="#112233")


def service(prefs: Preferences) -> tuple[UserNotificationService, Store, Queue]:
    store, queue = Store(), Queue()
    svc = UserNotificationService(
        notification_querier=store,  # type: ignore[arg-type]
        notification_queue=queue,  # type: ignore[arg-type]
        preferences_service=Prefs(prefs),  # type: ignore[arg-type]
        photo_querier=Photos(),  # type: ignore[arg-type]
        event_querier=Events(),  # type: ignore[arg-type]
    )
    return svc, store, queue


async def test_notification_names_its_event() -> None:
    svc, store, _ = service(Preferences())
    await svc.create_notification(user_id=uuid.uuid4(), type="face_match", payload={"photo_id": str(uuid.uuid4())})
    payload = store.created[0]["payload"]
    assert payload["event_name"] == "Hackathon"
    assert payload["event_logo_color"] == "#112233"
    assert payload["event_logo_url"].startswith(f"/events/{EVENT_ID}/logo")


async def test_switched_off_push_still_keeps_the_in_app_notification() -> None:
    from app.schema.internal.notification import UnifiedNotification

    svc, store, queue = service(Preferences(notify_needs_approval=False))
    await svc.create_notification(
        user_id=uuid.uuid4(),
        type="photo_approval",
        payload={},
        notification=UnifiedNotification(title="t", body="b", tokens=["tok"]),
    )
    assert store.created and not queue.sent


class Approvals:
    def __init__(self, pending: list[uuid.UUID]) -> None:
        self.pending = pending
        self.decided: list[uuid.UUID] = []

    async def list_pending_approval_photo_ids_for_user(self, *, user_id: uuid.UUID, event_id: Any):  # type: ignore[no-untyped-def]
        for pid in self.pending:
            yield pid

    async def update_photo_approval_decision(self, *, photo_id: uuid.UUID, decision: str, user_id: uuid.UUID) -> Any:
        self.decided.append(photo_id)
        return SimpleNamespace(photo_id=photo_id)

    async def get_photo_approvals_by_photo_id(self, *, photo_id: uuid.UUID):  # type: ignore[no-untyped-def]
        yield SimpleNamespace(user_id=uuid.uuid4(), decision="pending")


async def test_approve_all_decides_every_waiting_photo() -> None:
    pending = [uuid.uuid4(), uuid.uuid4()]
    approvals = Approvals(pending)
    svc = PhotoApprovalService(
        photo_approval_querier=approvals,  # type: ignore[arg-type]
        photo_querier=SimpleNamespace(lock_photos=AsyncMock()),  # type: ignore[arg-type]
        photo_face_querier=SimpleNamespace(),  # type: ignore[arg-type]
        photo_review_querier=AsyncMock(
            has_open_photo_review=AsyncMock(return_value=False)
        ),
        storage_service=SimpleNamespace(),  # type: ignore[arg-type]
    )
    results = await svc.decide_many(user_id=uuid.uuid4(), decision="approved")
    assert approvals.decided == pending
    assert set(results.values()) == {"pending"}
