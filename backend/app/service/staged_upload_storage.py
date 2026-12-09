from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import uuid

import filetype  # type: ignore[import-untyped]
from fastapi import HTTPException

from app.core.constant import MAX_DIRECT_UPLOAD_SIZE, STORED_PHOTO_TYPES
from app.core.exceptions import AppException
from app.infra.minio import (
    Bucket,
    DIRECT_UPLOAD_SOURCE_PREFIX,
    IMAGES_BUCKET_NAME,
    ObjectStat,
)


@dataclass(frozen=True)
class StoredObject:
    storage_key: str
    content_type: str
    file_name: str


@dataclass(frozen=True)
class ValidatedUploadObject(StoredObject):
    size_bytes: int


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
        data, file_name, content_type = await self.bucket.get(storage_key)
        return PreviewObject(data=data, file_name=file_name, content_type=content_type)

    async def create_presigned_staging_upload(
        self,
        *,
        upload_request_id: uuid.UUID,
        photo_id: uuid.UUID,
        file_name: str,
        expires_seconds: int,
    ) -> tuple[str, str]:
        # Raw direct uploads have their own expiring prefix. Drive staging and
        # accepted snapshots must never inherit this temporary-object policy.
        extension = Path(file_name).suffix.lower()
        storage_key = (
            f"{DIRECT_UPLOAD_SOURCE_PREFIX}{upload_request_id}/{photo_id}{extension}"
        )
        url = await self.bucket.presigned_put_url(
            storage_key, expires_seconds=expires_seconds
        )
        return storage_key, url

    async def stat_staging_object(self, storage_key: str) -> ObjectStat | None:
        return await self.bucket.stat(storage_key)

    async def validate_and_freeze_direct_upload(
        self, *, staging_storage_key: str, file_name: str
    ) -> ValidatedUploadObject:
        """Accept a bounded image snapshot outside the presigned PUT's key.

        Neither the stat metadata nor the PUT destination is trusted. Validate
        the exact downloaded bytes, then store those bytes at a fresh key that
        no client can overwrite with an outstanding upload URL.
        """
        stat = await self.stat_staging_object(staging_storage_key)
        if stat is None:
            raise AppException.bad_request(
                "Upload did not complete — file not found in storage. Retry the upload."
            )
        if stat.size <= 0 or stat.size > MAX_DIRECT_UPLOAD_SIZE:
            raise AppException.bad_request(
                f"File must contain between 1 and {MAX_DIRECT_UPLOAD_SIZE} bytes"
            )
        content_type = (stat.content_type or "").split(";", 1)[0].strip().lower()
        if content_type not in STORED_PHOTO_TYPES:
            raise AppException.image_format_error(
                "Only JPEG, PNG, HEIC and WebP photos can be uploaded."
            )

        try:
            data, _, _ = await self.bucket.get(
                staging_storage_key, max_size=MAX_DIRECT_UPLOAD_SIZE
            )
        except HTTPException as exc:
            if exc.status_code == 404:
                raise AppException.bad_request(
                    "Upload did not complete — file not found in storage. Retry the upload."
                ) from exc
            raise
        kind = filetype.guess(data)
        if kind is None or kind.mime not in STORED_PHOTO_TYPES:
            raise AppException.image_format_error(
                "Only JPEG, PNG, HEIC and WebP photos can be uploaded."
            )

        storage_key = (
            f"staging/confirmed-upload-requests/{uuid.uuid4()}.{kind.extension}"
        )
        await self.bucket.put_bytes(
            data=data,
            object_name=storage_key,
            content_type=kind.mime,
            filename=file_name,
        )
        return ValidatedUploadObject(
            storage_key=storage_key,
            content_type=kind.mime,
            file_name=file_name,
            size_bytes=len(data),
        )
