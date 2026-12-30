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


@pytest.mark.asyncio
async def test_an_import_keeps_its_options_and_a_stopped_one_is_queued_once() -> None:
    # The app's own engine: it is the one that turns jsonb into a dict and back.
    from app.infra.database import engine as app_engine

    options = {
        "visibility": "private",
        "day_number": None,
        "recursive": True,
        "auto_approve": True,
        "use_api_key": True,
    }
    tag = uuid.uuid4().hex
    async with app_engine.connect() as conn:
        tx = await conn.begin()
        try:
            staff = await _one(
                conn,
                "INSERT INTO staff_users (email, password, role) "
                "VALUES (:e, 'x', 'admin') RETURNING id",
                e=f"{tag}@example.com",
            )
            event = await _one(
                conn,
                "INSERT INTO events (name, event_code, event_date) "
                "VALUES (:n, :c, NOW()) RETURNING id",
                n=tag,
                c=tag,
            )
            groups = group_queries.AsyncQuerier(conn)
            group = await groups.create_upload_request_group(
                group_queries.CreateUploadRequestGroupParams(
                    event_id=event,
                    folder_id="folder",
                    requested_by=staff,
                    total_photo_count=0,
                    batch_count=0,
                    source="drive",
                    processing_status="pending",
                    import_options=options,
                )
            )
            assert group is not None
            assert group.import_options == options

            # Not stopped yet: nothing to resume.
            assert await groups.queue_upload_request_group_resume(id=group.id) is None

            await conn.execute(
                text(
                    "UPDATE upload_request_groups SET processing_status = 'failed', "
                    "error_message = 'Stopped after 20 of 45 photos' WHERE id = :g"
                ),
                {"g": group.id},
            )
            queued = await groups.queue_upload_request_group_resume(id=group.id)
            assert queued is not None
            assert queued.processing_status == "pending"
            assert queued.error_message is None
            assert queued.import_options == options
            # A second click finds it already queued.
            assert await groups.queue_upload_request_group_resume(id=group.id) is None

            # A stopped import with no options (started before they were kept)
            # or already rejected is never queued.
            for status, kept in (("pending", None), ("rejected", options)):
                await conn.execute(
                    text(
                        "UPDATE upload_request_groups SET processing_status = 'failed', "
                        "status = CAST(:s AS upload_request_status), "
                        "import_options = CAST(:o AS jsonb) WHERE id = :g"
                    ),
                    {"g": group.id, "s": status, "o": None if kept is None else kept},
                )
                assert (
                    await groups.queue_upload_request_group_resume(id=group.id) is None
                )
        finally:
            await tx.rollback()
