"""Adds the image size to face boxes stored before the photo worker recorded
it. The API leaves those boxes out until then.

    python -m app.tasks.backfill_face_image_sizes

Each such original is read from storage, or from its Drive copy, and decoded
the way the worker did, so the size matches the stored boxes. Safe to run
again: it only picks up what is still missing.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

from app.core.config import settings
from app.core.logger import configure_logger, logger
from app.infra.database import engine
from app.infra.minio import init_minio_client
from app.infra.redis import RedisClient
from app.service.face_embedding import FaceImagePayload, decode_image
from app.service.staff_drive import StaffDriveService
from app.service.user_photo import UserPhotoService
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photos as photo_queries
from db.generated import staff_drive_connections as staff_drive_queries
from db.generated import staff_user as staff_user_queries


@dataclass(frozen=True)
class BackfillResult:
    updated: int
    failed: int


async def backfill(
    photo_ids: Sequence[UUID],
    *,
    read: Callable[[UUID], Awaitable[bytes]],
    save: Callable[[UUID, int, int], Awaitable[None]],
) -> BackfillResult:
    """read gives a photo's original; save records its width and height."""
    updated = failed = 0
    for photo_id in photo_ids:
        try:
            payload = FaceImagePayload(
                filename=str(photo_id),
                content_type="",
                bytes=await read(photo_id),
            )
            height, width = (await asyncio.to_thread(decode_image, payload)).shape[:2]
            await save(photo_id, width, height)
        except Exception as exc:
            failed += 1
            logger.warning("Could not size the faces of photo %s: %s", photo_id, exc)
        else:
            updated += 1
    return BackfillResult(updated=updated, failed=failed)


async def _read_original(photo_id: UUID) -> bytes:
    async with engine.connect() as conn:
        # Autocommit: no transaction stays open while the photo downloads.
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        photo_querier = photo_queries.AsyncQuerier(conn)
        photo = await photo_querier.get_photo_by_id(id=photo_id)
        if photo is None:
            raise LookupError("photo deleted")
        photos = UserPhotoService(
            photo_querier=photo_querier,
            photo_face_querier=photo_face_queries.AsyncQuerier(conn),
            photo_approval_querier=photo_approval_queries.AsyncQuerier(conn),
            staff_drive_service=StaffDriveService(
                staff_user_querier=staff_user_queries.AsyncQuerier(conn),
                drive_connection_querier=staff_drive_queries.AsyncQuerier(conn),
                redis=RedisClient.get_instance(),
            ),
        )
        data, _, _ = await photos.read_photo(photo)
        return data


async def _save_size(photo_id: UUID, width: int, height: int) -> None:
    async with engine.begin() as conn:
        await photo_face_queries.AsyncQuerier(conn).set_face_image_size(
            photo_id=photo_id, image_width=width, image_height=height
        )


async def run() -> BackfillResult:
    await init_minio_client(
        minio_host=settings.MINIO_HOST,
        minio_port=settings.MINIO_API_PORT,
        minio_root_user=settings.MINIO_ROOT_USER,
        minio_root_password=settings.MINIO_ROOT_PASSWORD,
    )
    RedisClient.init(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD,
    )
    try:
        async with engine.begin() as conn:
            querier = photo_face_queries.AsyncQuerier(conn)
            photo_ids = [
                photo_id
                async for photo_id in querier.list_photos_missing_face_image_size()
            ]
        logger.info("%d photos have face boxes without a size", len(photo_ids))
        result = await backfill(photo_ids, read=_read_original, save=_save_size)
        logger.info("Done: %d sized, %d failed", result.updated, result.failed)
        return result
    finally:
        await RedisClient.get_instance().close()
        await engine.dispose()


if __name__ == "__main__":
    configure_logger()
    asyncio.run(run())
