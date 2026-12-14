from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import uuid

from app.core.constant import DEFAULT_CONTENT_TYPE, STORED_PHOTO_TYPES
from app.core.exceptions import AppException
from app.core.image_validation import PHOTO_SNIFF_BYTES, sniff_photo_type
from app.infra.minio import Bucket, IMAGES_BUCKET_NAME, ObjectStat


@dataclass(frozen=True)
class StoredObject:
    storage_key: str
    content_type: str
    file_name: str


@dataclass(frozen=True)
class PreviewObject:
    data: bytes
    content_type: str
    file_name: str


class StagedUploadStorageService:
    def __init__(self) -> None:
        self.bucket = Bucket(IMAGES_BUCKET_NAME, "")

    @staticmethod
    def build_staging_key(
        *,
        upload_request_id: uuid.UUID,
        photo_id: uuid.UUID,
        file_name: str,
    ) -> str:
        extension = Path(file_name).suffix.lower()
        return f"staging/upload-requests/{upload_request_id}/{photo_id}{extension}"

    @staticmethod
    def build_final_key(
        *,
        event_id: uuid.UUID,
        photo_id: uuid.UUID,
        file_name: str,
    ) -> str:
        extension = Path(file_name).suffix.lower()
        return f"events/{event_id}/{photo_id}{extension}"

    async def store_staging_object(
        self,
        *,
        upload_request_id: uuid.UUID,
        photo_id: uuid.UUID,
        file_name: str,
        content_type: str,
        data: bytes,
    ) -> StoredObject:
        storage_key = self.build_staging_key(
            upload_request_id=upload_request_id,
            photo_id=photo_id,
            file_name=file_name,
        )
        await self.bucket.put_bytes(
            data=data,
            object_name=storage_key,
            content_type=content_type,
            filename=file_name,
        )
        return StoredObject(
            storage_key=storage_key,
            content_type=content_type,
            file_name=file_name,
        )

    async def promote_to_final(
        self,
        *,
        event_id: uuid.UUID,
        photo_id: uuid.UUID,
        file_name: str,
        staging_storage_key: str,
    ) -> str:
        final_key = self.build_final_key(
            event_id=event_id,
            photo_id=photo_id,
            file_name=file_name,
        )
        await self.bucket.copy(
            source_object_name=staging_storage_key,
            target_object_name=final_key,
        )
        return final_key

    async def delete_storage_key(self, storage_key: str) -> None:
        try:
            await self.bucket.delete(storage_key)
        except Exception as exc:
            raise AppException.storage_error(
                "Failed to delete staged image from storage"
            ) from exc

    async def get_preview(self, storage_key: str) -> PreviewObject:
        data, file_name, _ = await self.bucket.get(storage_key)
        # The uploader of a direct upload can still overwrite the staged object
        # while its upload URL is valid, so the type sent is the one the bytes
        # have now, not the one stored or the one checked at confirm.
        content_type = sniff_photo_type(data) or DEFAULT_CONTENT_TYPE
        return PreviewObject(data=data, file_name=file_name, content_type=content_type)

    async def create_presigned_staging_upload(
        self,
        *,
        upload_request_id: uuid.UUID,
        photo_id: uuid.UUID,
        file_name: str,
        expires_seconds: int,
    ) -> tuple[str, str]:
        storage_key = self.build_staging_key(
            upload_request_id=upload_request_id,
            photo_id=photo_id,
            file_name=file_name,
        )
        url = await self.bucket.presigned_put_url(
            storage_key, expires_seconds=expires_seconds
        )
        return storage_key, url

    async def stat_staging_object(self, storage_key: str) -> ObjectStat | None:
        return await self.bucket.stat(storage_key)

    async def photo_type(self, storage_key: str) -> str | None:
        """The photo type of a stored object, or None when it is not a photo.

        The stored type of a direct upload is only what the uploader declared,
        so the first bytes are read and must be a photo too.
        """
        head, _, stored_type = await self.bucket.get(
            storage_key, length=PHOTO_SNIFF_BYTES
        )
        if stored_type.split(";", 1)[0].strip().lower() not in STORED_PHOTO_TYPES:
            return None
        return sniff_photo_type(head)
