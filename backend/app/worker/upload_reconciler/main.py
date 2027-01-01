import asyncio

from app.core.config import settings
from app.core.constant import MAX_EVENT_PHOTO_SIZE
from app.core.logger import logger
from app.infra.database import engine
from app.infra.minio import init_minio_client
from app.service.staged_upload_storage import StagedUploadStorageService
from db.generated import upload_request_photos as upload_request_photo_queries

storage_service = StagedUploadStorageService()


async def run_reconcile_pass() -> None:
    async with engine.begin() as conn:
        querier = upload_request_photo_queries.AsyncQuerier(conn)

        stale_photos = [
            photo
            async for photo in querier.list_stale_pending_transfer_photos(
                dollar_1=str(settings.DIRECT_UPLOAD_STALE_PENDING_MINUTES)
            )
        ]

        if not stale_photos:
            return

        confirmed = 0
        failed = 0
        for photo in stale_photos:
            stat = await storage_service.stat_staging_object(photo.staging_storage_key)
            # Same checks as a confirm from the browser: only photos within the
            # size limit are kept.
            photo_type = (
                await storage_service.photo_type(photo.staging_storage_key)
                if stat is not None and stat.size <= MAX_EVENT_PHOTO_SIZE
                else None
            )
            if stat is not None and photo_type is not None:
                await querier.confirm_upload_request_photo_transfer(
                    id=photo.id,
                    size_bytes=stat.size,
                    mime_type=photo_type,
                )
                confirmed += 1
            else:
                await querier.fail_upload_request_photo_transfer(id=photo.id)
                failed += 1

        logger.info(
            "upload_reconciler: reconciled %d stale photo(s) — %d confirmed, %d failed",
            len(stale_photos),
            confirmed,
            failed,
        )


async def main() -> None:
    # Standalone worker: the API's lifespan never runs here, so set up the
    # storage client before any reconcile pass touches MinIO.
    await init_minio_client(
        minio_host=settings.MINIO_HOST,
        minio_port=settings.MINIO_API_PORT,
        minio_root_user=settings.MINIO_ROOT_USER,
        minio_root_password=settings.MINIO_ROOT_PASSWORD,
    )
    logger.info(
        "Upload reconciler worker starting, poll_interval=%ds, stale_after=%dmin",
        settings.DIRECT_UPLOAD_RECONCILE_POLL_INTERVAL_SECONDS,
        settings.DIRECT_UPLOAD_STALE_PENDING_MINUTES,
    )
    while True:
        try:
            await run_reconcile_pass()
        except Exception:
            logger.exception("upload_reconciler: pass failed")
        await asyncio.sleep(settings.DIRECT_UPLOAD_RECONCILE_POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())
