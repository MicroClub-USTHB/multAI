"""Files are confirmed several at a time, each in its own transaction. Whichever
is last must see the others and approve the group."""

import asyncio
import uuid
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.service.upload_requests import UploadRequestsService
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
async def test_two_last_files_confirmed_together_approve_the_group(engine) -> None:
    tag = uuid.uuid4().hex
    async with engine.begin() as conn:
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
        request = await _one(
            conn,
            "INSERT INTO upload_requests "
            "(event_id, group_id, requested_by, photo_count, source) "
            "VALUES (:e, :g, :s, 2, 'direct') RETURNING id",
            e=event,
            g=group,
            s=staff,
        )
        photos = [
            await _one(
                conn,
                "INSERT INTO upload_request_photos (upload_request_id, file_name, "
                "mime_type, size_bytes, staging_storage_key, source, transfer_status) "
                "VALUES (:r, 'a.jpg', 'image/jpeg', 1, :k, 'direct', 'pending_upload') "
                "RETURNING id",
                r=request,
                k=f"{tag}-{n}",
            )
            for n in (1, 2)
        ]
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
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM events WHERE id = :e"), {"e": event})
            await conn.execute(
                text("DELETE FROM staff_users WHERE id = :s"), {"s": staff}
            )
