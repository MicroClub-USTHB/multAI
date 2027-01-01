from __future__ import annotations

import asyncio
import tempfile
from typing import IO
from uuid import UUID

from app.core.exceptions import AppException
from app.core.logger import logger
from app.infra.google_drive import GoogleDriveClient
from app.infra.minio import Bucket, IMAGES_BUCKET_NAME, ObjectStream
from app.service.staff_drive import StaffDriveService
from db.generated import photo_approvals as photo_approval_queries
from db.generated.models import Photo
from db.generated import photo_faces as photo_face_queries
from db.generated import photos as photo_queries
from db.generated.photos import (
    ListEventPhotosForUserParams,
    ListEventPhotosForUserRow,
    ListUserPhotosParams,
    ListUserPhotosRow,
)


def _temporary_file(data: bytes) -> IO[bytes]:
    """A file holding ``data``, gone once closed."""
    file = tempfile.TemporaryFile()
    file.write(data)
    file.seek(0)
    return file


class UserPhotoService:
    def __init__(
        self,
        *,
        photo_querier: photo_queries.AsyncQuerier,
        photo_face_querier: photo_face_queries.AsyncQuerier,
        photo_approval_querier: photo_approval_queries.AsyncQuerier,
        staff_drive_service: StaffDriveService,
    ) -> None:
        self._photo_querier = photo_querier
        self._photo_face_querier = photo_face_querier
        self._photo_approval_querier = photo_approval_querier
        self._staff_drive_service = staff_drive_service

    async def list_photos(
        self,
        *,
        user_id: UUID,
        event_id: UUID | None = None,
        sort: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> list[ListUserPhotosRow]:
        photos: list[ListUserPhotosRow] = []
        async for photo in self._photo_querier.list_user_photos(
            ListUserPhotosParams(
                user_id=user_id,
                column_2=event_id,  # type: ignore[arg-type]
                column_3=sort,
                limit=limit,
                offset=offset,
            )
        ):
            photos.append(photo)
        return photos

    async def list_event_photos(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
        sort: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> list[ListEventPhotosForUserRow]:
        photos: list[ListEventPhotosForUserRow] = []
        async for photo in self._photo_querier.list_event_photos_for_user(
            ListEventPhotosForUserParams(
                user_id=user_id,
                event_id=event_id,
                column_3=sort,
                limit=limit,
                offset=offset,
            )
        ):
            photos.append(photo)
        return photos

    async def count_event_photos(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
    ) -> int:
        count = await self._photo_querier.count_event_photos_for_user(
            user_id=user_id,
            event_id=event_id,
        )
        return count or 0

    async def get_photo_bytes(
        self,
        *,
        user_id: UUID,
        photo_id: UUID,
    ) -> tuple[bytes, str, str]:
        """Returns (image_bytes, filename, content_type).
        Tries MinIO first, falls back to Google Drive if cleaned up."""
        photo = await self.get_viewable_photo(user_id=user_id, photo_id=photo_id)
        return await self.read_photo(photo)

    async def get_viewable_photo(self, *, user_id: UUID, photo_id: UUID) -> Photo:
        """The photo, if this member may see it; raises otherwise."""
        photo = await self._photo_querier.get_photo_by_id(id=photo_id)
        if photo is None:
            raise AppException.not_found("Photo not found")

        # Members see the photos they are on and the photos with nobody on
        # them of the events they joined: never photos of others, public or not.
        if not await self._user_has_access(
            user_id, photo_id
        ) and not await self._photo_querier.is_event_photo_for_member(
            user_id=user_id, photo_id=photo_id
        ):
            raise AppException.forbidden("You don't have access to this photo")
        return photo

    async def read_photo(self, photo: Photo) -> tuple[bytes, str, str]:
        """(image_bytes, filename, content_type) of a photo already checked."""
        photo_id = photo.id
        # Try bucket first
        try:
            bucket = Bucket(IMAGES_BUCKET_NAME, "")
            data, filename, content_type = await bucket.get(photo.storage_key)
            return data, filename, content_type
        except Exception:
            logger.info("Photo %s not in bucket, trying Drive fallback", photo_id)

        return await self._read_from_drive(photo)

    async def open_photo(self, photo: Photo) -> ObjectStream:
        """``read_photo`` for a response: read piece by piece as it is sent."""
        try:
            return await Bucket(IMAGES_BUCKET_NAME, "").open(photo.storage_key)
        except Exception:
            logger.info("Photo %s not in bucket, trying Drive fallback", photo.id)

        data, filename, content_type = await self._read_from_drive(photo)
        # On disk, so the bytes are not held while a slow client reads them.
        file = await asyncio.to_thread(_temporary_file, data)
        return ObjectStream.from_file(
            file, size=len(data), content_type=content_type, filename=filename
        )

    async def _read_from_drive(self, photo: Photo) -> tuple[bytes, str, str]:
        # Fallback: photos.drive_file_id (set once drive_sync confirms an
        # approved direct-upload photo has been synced) takes priority since
        # it's the authoritative post-approval copy; upload_request_photos'
        # drive_file_id (the original *source* file for Drive-imported
        # photos) is the older path, kept for backward compatibility.
        drive_file_id = photo.drive_file_id
        if drive_file_id is None:
            drive_file_id = await self._photo_querier.get_drive_file_id_for_photo(
                final_storage_key=photo.storage_key,
            )
        if drive_file_id is None:
            raise AppException.not_found("Photo no longer available")

        # Get an access token from any active staff Drive connection
        access_token = await self._get_any_drive_token()

        # Our own copy of the photo: nothing to refuse here.
        download = await GoogleDriveClient.download_file(
            access_token=access_token,
            file_id=drive_file_id,
            max_bytes=None,
        )
        return download.content, download.metadata.name, download.metadata.mime_type

    async def _user_has_access(self, user_id: UUID, photo_id: UUID) -> bool:
        """Check if user has a face_match or photo_approval for this photo."""
        match = await self._photo_face_querier.user_has_face_match_for_photo(
            photo_id=photo_id,
            user_id=user_id,
        )
        if match is not None:
            return True
        async for (
            approval
        ) in self._photo_approval_querier.get_photo_approvals_by_photo_id(
            photo_id=photo_id
        ):
            if approval.user_id == user_id:
                return True
        return False

    async def _get_any_drive_token(self) -> str:
        """Get a valid Drive access token from the staff drive service.
        Uses the system/admin drive connection."""
        try:
            return await self._staff_drive_service.get_system_access_token()
        except Exception:
            raise AppException.internal_error(
                "No active Drive connection available to serve this photo"
            )
