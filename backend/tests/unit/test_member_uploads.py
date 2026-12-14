"""Issue #147: member photo uploads and their review."""

import datetime as dt
import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException

from app.service import member_uploads as module
from app.service.member_uploads import MemberUploadService

USER, EVENT, STAFF = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


class Bucket:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put_bytes(self, *, data: bytes, object_name: str, **_: Any) -> None:
        self.objects[object_name] = data


class Storage:
    def __init__(self) -> None:
        self.bucket = Bucket()

    async def promote_to_final(self, *, event_id: uuid.UUID, photo_id: uuid.UUID, file_name: str, staging_storage_key: str) -> str:
        key = f"events/{event_id}/{photo_id}.jpg"
        self.bucket.objects[key] = self.bucket.objects[staging_storage_key]
        return key

    async def delete_storage_key(self, key: str) -> None:
        self.bucket.objects.pop(key, None)


class Uploads:
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, Any] = {}

    async def count_recent_member_uploads(self, *, user_id: uuid.UUID) -> int:
        return len(self.rows)

    async def create_member_upload(self, arg: Any) -> Any:
        row = SimpleNamespace(**vars(arg), status="pending", rejection_reason=None, photo_id=None,
                              created_at=dt.datetime.now(), reviewed_at=None)
        self.rows[arg.id] = row
        return row

    async def get_member_upload(self, *, id: uuid.UUID) -> Any:
        return self.rows.get(id)

    async def review_member_upload(self, arg: Any) -> Any:
        row = self.rows.get(arg.id)
        if row is None or row.status != "pending":
            return None
        row.status, row.photo_id, row.rejection_reason = arg.status, arg.photo_id, arg.rejection_reason
        return row


class Participants:
    async def is_user_in_event(self, *, event_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        return event_id == EVENT


class Photos:
    def __init__(self) -> None:
        self.created: list[Any] = []

    async def create_photo(self, arg: Any) -> Any:
        photo = SimpleNamespace(id=uuid.uuid4(), event_id=arg.event_id, storage_key=arg.storage_key)
        self.created.append(arg)
        return photo


class Notes:
    def __init__(self) -> None:
        self.types: list[str] = []

    async def create_notification(self, **kw: Any) -> None:
        self.types.append(kw["type"])


@pytest.fixture
def svc(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    published: list[Any] = []

    async def publish(subject: Any, payload: bytes) -> None:
        published.append(payload)

    monkeypatch.setattr(module.NatsClient, "js_publish", publish)
    storage, uploads, photos, notes = Storage(), Uploads(), Photos(), Notes()
    service = MemberUploadService(
        querier=uploads, participant_querier=Participants(), photo_querier=photos,  # type: ignore[arg-type]
        storage=storage, notifications=notes,  # type: ignore[arg-type]
    )
    return SimpleNamespace(service=service, storage=storage, photos=photos, notes=notes, published=published)


async def send(svc: Any) -> Any:
    return await svc.service.create(user_id=USER, event_id=EVENT, data=b"img", content_type="image/jpeg", filename="a.jpg")


async def test_only_participants_can_send(svc) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(HTTPException):
        await svc.service.create(user_id=USER, event_id=uuid.uuid4(), data=b"x", content_type="image/jpeg", filename="a.jpg")


async def test_approve_makes_an_event_photo_and_queues_it(svc) -> None:  # type: ignore[no-untyped-def]
    upload = await send(svc)
    done = await svc.service.approve(upload.id, staff_id=STAFF)
    assert done.status == "approved" and done.photo_id
    assert svc.photos.created[0].source == "member"
    assert svc.published and upload.storage_key not in svc.storage.bucket.objects
    assert svc.notes.types == ["personal_upload_added"]
    with pytest.raises(HTTPException):  # reviewed once
        await svc.service.reject(upload.id, staff_id=STAFF, reason=None)


async def test_reject_deletes_the_staged_file(svc) -> None:  # type: ignore[no-untyped-def]
    upload = await send(svc)
    done = await svc.service.reject(upload.id, staff_id=STAFF, reason="Blurry")
    assert done.status == "rejected" and done.rejection_reason == "Blurry"
    assert not svc.storage.bucket.objects
    assert svc.notes.types == ["personal_upload_rejected"]
