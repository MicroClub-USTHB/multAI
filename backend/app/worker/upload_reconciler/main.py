import asyncio

from fastapi import HTTPException

from app.core.config import settings
from app.core.logger import logger
from app.infra.database import engine
from app.service.staged_upload_storage import StagedUploadStorageService
from db.generated import upload_request_photos as upload_request_photo_queries

storage_service = StagedUploadStorageService()


async def _delete_snapshot_best_effort(storage_key: str) -> None:
    try:
        await storage_service.delete_storage_key(storage_key)
    except Exception:
        logger.exception(
            "upload_reconciler: failed to delete unused snapshot %s", storage_key
        )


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
            try:
                snapshot = await storage_service.validate_and_freeze_direct_upload(
                    staging_storage_key=photo.staging_storage_key,
                    file_name=photo.file_name,
                )
            except HTTPException as exc:
                if exc.status_code != 400:
                    raise
                result = await querier.fail_upload_request_photo_transfer(id=photo.id)
                if result is not None:
                    failed += 1
                continue

            try:
                result = await querier.confirm_upload_request_photo_transfer(
                    id=photo.id,
                    size_bytes=snapshot.size_bytes,
                    mime_type=snapshot.content_type,
                    staging_storage_key=snapshot.storage_key,
                )
            except Exception:
                await _delete_snapshot_best_effort(snapshot.storage_key)
                raise
            if result is None:
                # Another confirmer won. Its independently named snapshot must
                # stay intact; only this attempt's unused object is removed.
                await _delete_snapshot_best_effort(snapshot.storage_key)
            else:
                confirmed += 1

        logger.info(
            "upload_reconciler: reconciled %d stale photo(s) — %d confirmed, %d failed",
            len(stale_photos),
            confirmed,
            failed,
        )


async def main() -> None:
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
