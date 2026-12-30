"""The queries a Drive folder import relies on to skip files and to resume."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from db.generated import upload_request_groups as group_queries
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


@pytest.mark.asyncio
async def test_a_stopped_import_can_be_resumed_and_ends_listing_skipped_files(
    engine,
) -> None:
    tag = uuid.uuid4().hex
    async with engine.connect() as conn:
        tx = await conn.begin()
        try:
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
            group_id = await _one(
                conn,
                "INSERT INTO upload_request_groups "
                "(event_id, requested_by, source, processing_status, error_message) "
                "VALUES (:e, :s, 'drive', 'failed', 'Stopped after 20 of 45 photos') "
                "RETURNING id",
                e=event,
                s=staff,
            )
            groups = group_queries.AsyncQuerier(conn)
            requests = request_queries.AsyncQuerier(conn)

            resumed = await groups.start_upload_request_group_processing(id=group_id)
            assert resumed is not None
            assert resumed.processing_status == "running"
            assert resumed.error_message is None

            request = await requests.create_upload_request(
                request_queries.CreateUploadRequestParams(
                    event_id=event,
                    group_id=group_id,
                    drive_file_id=None,
                    requested_by=staff,
                    photo_count=20,
                    source="drive",
                )
            )
            assert request is not None
            resized = await requests.set_upload_request_photo_count(
                id=request.id, photo_count=19
            )
            assert resized is not None and resized.photo_count == 19

            done = await groups.complete_upload_request_group_processing(
                group_queries.CompleteUploadRequestGroupProcessingParams(
                    id=group_id,
                    total_photo_count=45,
                    batch_count=3,
                    processed_photo_count=44,
                    failed_photo_count=1,
                    error_message="1 file(s) could not be imported: a.jpg: gone",
                )
            )
            assert done is not None
            assert done.processing_status == "completed"
            assert done.error_message == "1 file(s) could not be imported: a.jpg: gone"

            # A finished import is not started again.
            assert (
                await groups.start_upload_request_group_processing(id=group_id) is None
            )
        finally:
            await tx.rollback()
