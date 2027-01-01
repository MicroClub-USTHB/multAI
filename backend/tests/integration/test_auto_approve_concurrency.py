"""Files are confirmed several at a time, each in its own transaction. Whichever
is last must see the others and approve the group."""

import asyncio
import uuid
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.infra.minio import ObjectStat
from app.service.upload_requests import UploadRequestsService
from db.generated import photos as final_photo_queries
from db.generated import staff_user as staff_queries
from db.generated import upload_request_groups as group_queries
from db.generated import upload_request_photos as photo_queries
from db.generated import upload_requests as request_queries

pytestmark = pytest.mark.integration


@pytest.fixture
async def engine():
    url = (
        f"postgresql+asyncpg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )
    eng = create_async_engine(url)
    yield eng
    await eng.dispose()


async def _one(conn, sql: str, **params) -> uuid.UUID:
    return (await conn.execute(text(sql), params)).scalar_one()


def _service(conn) -> UploadRequestsService:
    service = UploadRequestsService(
        upload_request_group_querier=group_queries.AsyncQuerier(conn),
        upload_request_querier=request_queries.AsyncQuerier(conn),
        upload_request_photo_querier=photo_queries.AsyncQuerier(conn),
        photo_querier=AsyncMock(),
        staged_upload_storage=AsyncMock(),
        staff_drive_service=AsyncMock(),
        staff_notifications_service=AsyncMock(),
        audit_service=AsyncMock(),
    )
    service.approve_group = AsyncMock()  # the decision, not the file copying
    return service


async def _uploaded(conn, photo_id: uuid.UUID) -> None:
    await conn.execute(
        text(
            "UPDATE upload_request_photos SET transfer_status = 'uploaded' "
            "WHERE id = :p"
        ),
        {"p": photo_id},
    )


@pytest.mark.asyncio
async def _seed_group(conn, tag: str) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    staff = await _one(
        conn,
        "INSERT INTO staff_users (email, password, role) "
        "VALUES (:e, 'x', 'multi') RETURNING id",
        e=f"{tag}@example.com",
    )
    event = await _one(
        conn,
        "INSERT INTO events (name, event_code, event_date) "
        "VALUES (:n, :c, NOW()) RETURNING id",
        n=tag,
        c=tag,
    )
    group = await _one(
        conn,
        "INSERT INTO upload_request_groups "
        "(event_id, requested_by, source, processing_status) "
        "VALUES (:e, :s, 'direct', 'completed') RETURNING id",
        e=event,
        s=staff,
    )
    return staff, event, group


async def _seed_request(
    conn, staff, event, group, *, keys: list[str], transfer_status: str
) -> tuple[uuid.UUID, list[uuid.UUID]]:
    request = await _one(
        conn,
        "INSERT INTO upload_requests "
        "(event_id, group_id, requested_by, photo_count, source) "
        "VALUES (:e, :g, :s, :n, 'direct') RETURNING id",
        e=event,
        g=group,
        s=staff,
        n=len(keys),
    )
    photos = [
        await _one(
            conn,
            "INSERT INTO upload_request_photos (upload_request_id, file_name, "
            "mime_type, size_bytes, staging_storage_key, source, transfer_status) "
            "VALUES (:r, 'a.jpg', 'image/jpeg', 1, :k, 'direct', :t) "
            "RETURNING id",
            r=request,
            k=key,
            t=transfer_status,
        )
        for key in keys
    ]
    return request, photos


async def _delete_seed(engine, staff, event) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM events WHERE id = :e"), {"e": event})
        await conn.execute(text("DELETE FROM staff_users WHERE id = :s"), {"s": staff})


async def test_two_last_files_confirmed_together_approve_the_group(engine) -> None:
    tag = uuid.uuid4().hex
    async with engine.begin() as conn:
        staff, event, group = await _seed_group(conn, tag)
        request, photos = await _seed_request(
            conn,
            staff,
            event,
            group,
            keys=[f"{tag}-1", f"{tag}-2"],
            transfer_status="pending_upload",
        )
    try:
        async with engine.connect() as first, engine.connect() as second:
            first_tx, second_tx = await first.begin(), await second.begin()
            await _uploaded(first, photos[0])
            await _uploaded(second, photos[1])
            first_service, second_service = _service(first), _service(second)

            await second_service._maybe_auto_approve_group(
                upload_request_id=request, approved_by=AsyncMock()
            )
            waiting = asyncio.create_task(
                first_service._maybe_auto_approve_group(
                    upload_request_id=request, approved_by=AsyncMock()
                )
            )
            await asyncio.sleep(0.5)
            await second_tx.commit()
            await asyncio.wait_for(waiting, timeout=10)
            await first_tx.commit()

        approvals = (
            first_service.approve_group.await_count
            + second_service.approve_group.await_count
        )
        assert approvals == 1
    finally:
        await _delete_seed(engine, staff, event)


async def test_a_refused_file_leaves_the_whole_group_pending(engine) -> None:
    """Auto approval only logs a failure, and the confirm it runs in still
    commits. So a group whose second batch is refused must not keep its first
    batch approved: nobody could approve or reject the group after that."""
    tag = uuid.uuid4().hex
    async with engine.begin() as conn:
        staff, event, group = await _seed_group(conn, tag)
        requests = [
            (
                await _seed_request(
                    conn,
                    staff,
                    event,
                    group,
                    keys=[f"{tag}-{n}"],
                    transfer_status="uploaded",
                )
            )[0]
            for n in (1, 2)
        ]
    try:
        async with engine.begin() as conn:
            service = UploadRequestsService(
                upload_request_group_querier=group_queries.AsyncQuerier(conn),
                upload_request_querier=request_queries.AsyncQuerier(conn),
                upload_request_photo_querier=photo_queries.AsyncQuerier(conn),
                photo_querier=final_photo_queries.AsyncQuerier(conn),
                staged_upload_storage=AsyncMock(),
                staff_drive_service=AsyncMock(),
                staff_notifications_service=AsyncMock(),
                audit_service=AsyncMock(),
            )
            storage = service.staged_upload_storage
            storage.promote_to_final.side_effect = lambda **kwargs: (
                f"events/{event}/{kwargs['photo_id']}.jpg"
            )
            storage.stat_staging_object.return_value = ObjectStat(
                size=1000, content_type="image/jpeg"
            )
            # The second batch's file was replaced after its confirm.
            storage.photo_type.side_effect = ["image/jpeg", None]
            requested_by = await staff_queries.AsyncQuerier(conn).get_staff_user_by_id(
                id=staff
            )

            await service._maybe_auto_approve_group(
                upload_request_id=requests[1], approved_by=requested_by
            )

        async with engine.connect() as conn:
            statuses = (
                await conn.execute(
                    text("SELECT status FROM upload_requests WHERE group_id = :g"),
                    {"g": group},
                )
            ).scalars()
            assert [str(status) for status in statuses] == ["pending", "pending"]
            created = await conn.execute(
                text("SELECT count(*) FROM photos WHERE event_id = :e"), {"e": event}
            )
            assert created.scalar_one() == 0
        assert storage.photo_type.await_count == 2
    finally:
        await _delete_seed(engine, staff, event)
