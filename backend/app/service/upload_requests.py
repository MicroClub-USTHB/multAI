from collections import defaultdict
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import asyncio
import json
from typing import Literal
import urllib.error
import uuid

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.constant import MAX_EVENT_PHOTO_SIZE, AuditEventType
from app.core.exceptions import AppException
from app.core.logger import logger
from app.infra.google_drive import (
    DriveFileTooLarge,
    GoogleDriveClient,
    GoogleDriveFileDownload,
    GoogleDriveFileMetadata,
)
from app.infra.minio import ObjectStream
from app.infra.nats import NatsClient, NatsSubjects
from app.schema.internal.uploads import DirectFileInput, UploadPhotoInput
from app.service.audit import AuditService
from app.service.staged_upload_storage import StagedUploadStorageService
from app.service.staff_drive import StaffDriveService
from app.service.staff_notifications import StaffNotificationsService
from db.generated import photos as photo_queries
from db.generated import upload_request_groups as upload_request_group_queries
from db.generated import upload_request_photos as upload_request_photo_queries
from db.generated import upload_requests as upload_request_queries
from db.generated.models import (
    Photo,
    StaffRole,
    StaffUser,
    UploadRequest,
    UploadRequestGroup,
    UploadRequestPhoto,
)
from app.worker.upload_group_worker.schema.event import UploadGroupImportRequestedEvent


@dataclass
class _StagedDrivePhoto:
    """A Drive photo downloaded and stored in staging, not yet in the database."""

    photo: UploadPhotoInput
    metadata: GoogleDriveFileMetadata
    storage_key: str


@dataclass(frozen=True)
class _SkippedDrivePhoto:
    """A Drive file a folder import left out, and why."""

    drive_file_id: str
    file_name: str
    reason: str


@dataclass(frozen=True)
class _DriveImportOptions:
    """How a Drive folder import was started, kept on the group to resume it."""

    visibility: str
    day_number: int | None
    recursive: bool
    auto_approve: bool
    use_api_key: bool

    def as_json(self) -> dict[str, object]:
        return {
            "visibility": self.visibility,
            "day_number": self.day_number,
            "recursive": self.recursive,
            "auto_approve": self.auto_approve,
            "use_api_key": self.use_api_key,
        }

    @classmethod
    def from_json(cls, raw: object) -> "_DriveImportOptions | None":
        if isinstance(raw, str):  # asyncpg hands jsonb back as text
            try:
                raw = json.loads(raw)
            except ValueError:
                return None
        if not isinstance(raw, dict) or not isinstance(raw.get("visibility"), str):
            return None
        day_number = raw.get("day_number")
        return cls(
            visibility=raw["visibility"],
            day_number=day_number if isinstance(day_number, int) else None,
            recursive=bool(raw.get("recursive", False)),
            auto_approve=bool(raw.get("auto_approve", False)),
            use_api_key=bool(raw.get("use_api_key", False)),
        )


class _DriveFileUnavailable(HTTPException):
    """One Drive file cannot be imported: gone, no longer shared, or not an image
    the import takes. It keeps the status and detail of the original error, so a
    caller that does not skip files sees the same error as before."""

    def __init__(self, original: HTTPException, *, reason: str) -> None:
        super().__init__(status_code=original.status_code, detail=original.detail)
        self.reason = reason


_DRIVE_LIMIT_WORDS = ("ratelimit", "rate limit", "quota", "automated queries")


def _unavailable_drive_file_reason(exc: BaseException) -> str | None:
    """Why Drive refused this one file, or None when the error is not about the
    file (throttling, the key or token, Google itself): those stop the import."""
    cause = exc.__cause__
    while cause is not None and not isinstance(cause, urllib.error.HTTPError):
        cause = cause.__cause__
    if cause is None:
        return None
    body = cause.msg if isinstance(cause.msg, str) else ""
    if any(word in body.lower() for word in _DRIVE_LIMIT_WORDS):
        return None
    if cause.code in (404, 410):
        return "not found on Google Drive (deleted, moved or no longer shared)"
    if cause.code == 403:
        return "Google Drive refused the download (no longer shared)"
    return None


@dataclass
class UploadRequestDetails:
    request: UploadRequest
    photos: list[UploadRequestPhoto]


@dataclass
class UploadRequestGroupDetails:
    group: UploadRequestGroup
    requests: list[UploadRequestDetails]


class UploadRequestsService:
    _allowed_mime_types = {"image/jpeg", "image/png", "image/webp"}
    _max_photo_size_bytes = MAX_EVENT_PHOTO_SIZE
    _max_request_batch_size = 20
    _promote_concurrency = 8
    _import_finished_statuses = {"completed", "failed"}

    def __init__(
        self,
        upload_request_group_querier: upload_request_group_queries.AsyncQuerier,
        upload_request_querier: upload_request_queries.AsyncQuerier,
        upload_request_photo_querier: upload_request_photo_queries.AsyncQuerier,
        photo_querier: photo_queries.AsyncQuerier,
        staged_upload_storage: StagedUploadStorageService,
        staff_drive_service: StaffDriveService,
        staff_notifications_service: StaffNotificationsService,
        audit_service: AuditService | None = None,
    ):
        self.upload_request_group_querier = upload_request_group_querier
        self.upload_request_querier = upload_request_querier
        self.upload_request_photo_querier = upload_request_photo_querier
        self.photo_querier = photo_querier
        self.staged_upload_storage = staged_upload_storage
        self.staff_drive_service = staff_drive_service
        self.staff_notifications_service = staff_notifications_service
        self.audit_service = audit_service
        # Events held back until the caller commits (see defer_events).
        self._deferred_events: list[tuple[NatsSubjects, dict[str, object]]] | None
        self._deferred_events = None

    @staticmethod
    def _status_value(status: object) -> str:
        return getattr(status, "value", str(status))

    @staticmethod
    def _role_value(role: object) -> str:
        return getattr(role, "value", str(role))

    @staticmethod
    def _chunk_photo_inputs(
        photos: Sequence[UploadPhotoInput],
        chunk_size: int,
    ) -> list[list[UploadPhotoInput]]:
        return [
            list(photos[index : index + chunk_size])
            for index in range(0, len(photos), chunk_size)
        ]

    @staticmethod
    def _raise_integrity_error(exc: IntegrityError) -> None:
        orig = getattr(exc, "orig", None)
        sqlstate = getattr(orig, "sqlstate", None)

        if sqlstate == "23503":
            raise AppException.bad_request("Invalid event reference") from exc
        if sqlstate == "23505":
            raise AppException.conflict(
                "Duplicate photo in upload request batch"
            ) from exc

        raise AppException.internal_error("Failed to persist upload request") from exc

    def _validate_downloaded_photo(
        self, downloaded_photo: GoogleDriveFileDownload
    ) -> None:
        metadata = downloaded_photo.metadata
        if metadata.mime_type not in self._allowed_mime_types:
            raise AppException.image_format_error(
                "Unsupported image format from Google Drive"
            )
        if metadata.size_bytes <= 0 or metadata.size_bytes > self._max_photo_size_bytes:
            raise AppException.bad_request(
                "Google Drive image exceeds maximum allowed size"
            )

    def _is_supported_image(self, metadata: GoogleDriveFileMetadata) -> bool:
        return (
            metadata.mime_type in self._allowed_mime_types and metadata.size_bytes > 0
        )

    @staticmethod
    def _validate_create_request_inputs(photos: Sequence[UploadPhotoInput]) -> None:
        if not photos:
            raise AppException.bad_request("At least one photo is required")
        if len(photos) > UploadRequestsService._max_request_batch_size:
            raise AppException.bad_request("A batch can contain at most 20 photos")

        drive_file_ids = [photo.drive_file_id for photo in photos]
        if len(drive_file_ids) != len(set(drive_file_ids)):
            raise AppException.conflict(
                "Duplicate drive_file_id found in upload request batch"
            )

    async def _cleanup_created_photos(
        self, created_photos: Sequence[UploadRequestPhoto]
    ) -> None:
        for created_photo in created_photos:
            try:
                await self.staged_upload_storage.delete_storage_key(
                    created_photo.staging_storage_key
                )
            except Exception:
                logger.warning(
                    "Failed to clean staged object %s after create failure",
                    created_photo.staging_storage_key,
                )

    async def _delete_upload_request_best_effort(
        self, upload_request_id: uuid.UUID
    ) -> None:
        try:
            await self.upload_request_querier.delete_upload_request(
                id=upload_request_id
            )
        except Exception as exc:
            logger.warning(
                "Failed to delete upload request %s after a failed batch: %s",
                upload_request_id,
                exc,
            )

    async def _cleanup_finalized_objects(self, storage_keys: Sequence[str]) -> None:
        for storage_key in storage_keys:
            try:
                await self.staged_upload_storage.delete_storage_key(storage_key)
            except Exception:
                logger.warning(
                    "Failed to clean finalized object %s after approval failure",
                    storage_key,
                )

    async def _delete_staging_objects_best_effort(
        self,
        staged_photos: Sequence[UploadRequestPhoto],
    ) -> None:
        for staged_photo in staged_photos:
            try:
                await self.staged_upload_storage.delete_storage_key(
                    staged_photo.staging_storage_key
                )
            except Exception as exc:
                logger.warning(
                    "Failed to delete staging object %s: %s",
                    staged_photo.staging_storage_key,
                    exc,
                )

    async def _list_group_requests(
        self, group_id: uuid.UUID
    ) -> list[UploadRequestDetails]:
        requests = [
            request
            async for request in self.upload_request_querier.list_upload_requests_by_group_id(
                group_id=group_id
            )
        ]
        photos_by_request_id = await self._list_request_photos_by_request_ids(
            [request.id for request in requests]
        )
        return [
            UploadRequestDetails(
                request=request, photos=photos_by_request_id.get(request.id, [])
            )
            for request in requests
        ]

    async def _list_request_photos_by_request_ids(
        self,
        request_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, list[UploadRequestPhoto]]:
        photos_by_request_id: dict[uuid.UUID, list[UploadRequestPhoto]] = defaultdict(
            list
        )
        if not request_ids:
            return photos_by_request_id

        async for photo in self.upload_request_photo_querier.list_upload_request_photos_by_upload_request_ids(
            dollar_1=list(request_ids)
        ):
            photos_by_request_id[photo.upload_request_id].append(photo)

        return photos_by_request_id

    async def _download_and_stage_photo(
        self,
        *,
        upload_request_id: uuid.UUID,
        photo: UploadPhotoInput,
        access_token: str,
        metadata: GoogleDriveFileMetadata | None = None,
    ) -> _StagedDrivePhoto:
        """Download one Drive file and put it in staging storage (no database).

        Raises _DriveFileUnavailable when the problem is this file alone."""
        try:
            downloaded_photo = await GoogleDriveClient.download_file(
                access_token=access_token,
                file_id=photo.drive_file_id,
                metadata=metadata,
            )
        except HTTPException as exc:
            reason = (
                str(exc.detail)
                if isinstance(exc, DriveFileTooLarge)
                else _unavailable_drive_file_reason(exc)
            )
            if reason is None:
                raise
            raise _DriveFileUnavailable(exc, reason=reason) from exc
        try:
            self._validate_downloaded_photo(downloaded_photo)
        except HTTPException as exc:
            raise _DriveFileUnavailable(exc, reason=str(exc.detail)) from exc

        stored_object = await self.staged_upload_storage.store_staging_object(
            upload_request_id=upload_request_id,
            photo_id=uuid.uuid4(),
            file_name=downloaded_photo.metadata.name,
            content_type=downloaded_photo.metadata.mime_type,
            data=downloaded_photo.content,
        )
        return _StagedDrivePhoto(
            photo=photo,
            metadata=downloaded_photo.metadata,
            storage_key=stored_object.storage_key,
        )

    async def _download_and_stage_photos(
        self,
        *,
        upload_request_id: uuid.UUID,
        photos: Sequence[UploadPhotoInput],
        access_token: str,
        metadata_by_file_id: Mapping[str, GoogleDriveFileMetadata],
        skipped_out: list[_SkippedDrivePhoto] | None = None,
    ) -> list[_StagedDrivePhoto]:
        """Download and stage ``photos`` a few at a time, in input order.

        Downloads are network-bound (each runs in a thread), so they overlap
        well. If any fails, the ones that were stored are deleted and the first
        error is raised. With ``skipped_out``, a file that is unavailable on its
        own (gone, no longer shared, not an image) is added there instead and
        the others are kept.
        """
        semaphore = asyncio.Semaphore(max(1, settings.DRIVE_IMPORT_CONCURRENCY))

        async def stage(photo: UploadPhotoInput) -> _StagedDrivePhoto:
            async with semaphore:
                return await self._download_and_stage_photo(
                    upload_request_id=upload_request_id,
                    photo=photo,
                    access_token=access_token,
                    metadata=metadata_by_file_id.get(photo.drive_file_id),
                )

        results = await asyncio.gather(
            *(stage(photo) for photo in photos), return_exceptions=True
        )
        staged = [r for r in results if isinstance(r, _StagedDrivePhoto)]
        failures = [
            (photo, result)
            for photo, result in zip(photos, results)
            if isinstance(result, BaseException)
        ]
        error = next(
            (
                failure
                for _, failure in failures
                if skipped_out is None or not isinstance(failure, _DriveFileUnavailable)
            ),
            None,
        )
        if error is not None:
            await self._delete_staged_keys_best_effort(
                [item.storage_key for item in staged]
            )
            raise error
        if skipped_out is not None:
            for photo, failure in failures:
                assert isinstance(failure, _DriveFileUnavailable)
                metadata = metadata_by_file_id.get(photo.drive_file_id)
                skipped_out.append(
                    _SkippedDrivePhoto(
                        drive_file_id=photo.drive_file_id,
                        file_name=metadata.name if metadata else photo.drive_file_id,
                        reason=failure.reason,
                    )
                )
        return staged

    async def _delete_staged_keys_best_effort(self, storage_keys: Sequence[str]) -> None:
        for storage_key in storage_keys:
            try:
                await self.staged_upload_storage.delete_storage_key(storage_key)
            except Exception:
                logger.warning("Failed to clean staged object %s", storage_key)

    async def _insert_staged_photo(
        self,
        *,
        upload_request_id: uuid.UUID,
        staged: _StagedDrivePhoto,
    ) -> UploadRequestPhoto:
        photo = staged.photo
        try:
            created_photo = (
                await self.upload_request_photo_querier.create_upload_request_photo(
                    upload_request_photo_queries.CreateUploadRequestPhotoParams(
                        upload_request_id=upload_request_id,
                        drive_file_id=photo.drive_file_id,
                        file_name=staged.metadata.name,
                        mime_type=staged.metadata.mime_type,
                        size_bytes=staged.metadata.size_bytes,
                        staging_storage_key=staged.storage_key,
                        taken_at=photo.taken_at,
                        day_number=photo.day_number,
                        visibility=photo.visibility,
                        status="staged",
                    )
                )
            )
        except IntegrityError:
            await self._delete_staged_keys_best_effort([staged.storage_key])
            raise

        if created_photo is None:
            await self._delete_staged_keys_best_effort([staged.storage_key])
            raise AppException.internal_error("Failed to create staged upload photo")

        return created_photo

    async def _shrink_request_to_staged(
        self,
        upload_request: UploadRequest,
        staged_photos: Sequence[_StagedDrivePhoto],
    ) -> UploadRequest:
        """Some files of the batch were left out: count only the staged ones."""
        resized = await self.upload_request_querier.set_upload_request_photo_count(
            id=upload_request.id, photo_count=len(staged_photos)
        )
        if resized is None:
            await self._delete_staged_keys_best_effort(
                [item.storage_key for item in staged_photos]
            )
            raise AppException.internal_error("Failed to update upload request")
        return resized

    async def _create_request_with_access_token(
        self,
        *,
        event_id: uuid.UUID,
        photos: Sequence[UploadPhotoInput],
        requested_by: StaffUser,
        access_token: str,
        group_id: uuid.UUID | None = None,
        publish_event: bool = True,
        metadata_by_file_id: Mapping[str, GoogleDriveFileMetadata] | None = None,
        skipped_out: list[_SkippedDrivePhoto] | None = None,
    ) -> UploadRequestDetails | None:
        """Create one upload request and stage its photos.

        With ``skipped_out``, files unavailable on their own are left out and
        listed there; None is returned when none of the photos could be taken.
        """
        self._validate_create_request_inputs(photos)
        upload_request = None
        try:
            upload_request = await self.upload_request_querier.create_upload_request(
                upload_request_queries.CreateUploadRequestParams(
                    event_id=event_id,
                    group_id=group_id,
                    drive_file_id=None,
                    requested_by=requested_by.id,
                    photo_count=len(photos),
                    source="drive",
                )
            )
        except IntegrityError as exc:
            self._raise_integrity_error(exc)
        if upload_request is None:
            raise AppException.internal_error("Failed to create upload request")

        # Downloads run in parallel; database writes stay one at a time (the
        # connection cannot run two statements at once).
        try:
            staged_photos = await self._download_and_stage_photos(
                upload_request_id=upload_request.id,
                photos=photos,
                access_token=access_token,
                metadata_by_file_id=metadata_by_file_id or {},
                skipped_out=skipped_out,
            )
        except Exception:
            await self._delete_upload_request_best_effort(upload_request.id)
            raise
        if len(staged_photos) < len(photos):
            if not staged_photos:
                await self.upload_request_querier.delete_upload_request(
                    id=upload_request.id
                )
                return None
            upload_request = await self._shrink_request_to_staged(
                upload_request, staged_photos
            )
        created_photos: list[UploadRequestPhoto] = []
        try:
            for staged in staged_photos:
                created_photos.append(
                    await self._insert_staged_photo(
                        upload_request_id=upload_request.id,
                        staged=staged,
                    )
                )
        except Exception as exc:
            # The failing insert already removed its own object.
            await self._delete_staged_keys_best_effort(
                [s.storage_key for s in staged_photos[len(created_photos) + 1 :]]
            )
            await self._cleanup_created_photos(created_photos)
            if isinstance(exc, IntegrityError):
                self._raise_integrity_error(exc)
            raise

        if publish_event:
            await self._publish_event(
                subject=NatsSubjects.STAFF_UPLOAD_REQUEST_CREATED,
                payload={
                    "upload_request_id": str(upload_request.id),
                    "event_id": str(upload_request.event_id),
                    "requested_by": str(requested_by.id),
                    "photo_count": upload_request.photo_count,
                    "group_id": str(group_id) if group_id is not None else None,
                },
            )

        return UploadRequestDetails(request=upload_request, photos=created_photos)

    async def _approve_request_without_side_effects(
        self,
        *,
        request_id: uuid.UUID,
        approved_by: StaffUser,
    ) -> tuple[UploadRequest, list[UploadRequestPhoto], list[str], list[Photo]]:
        existing = await self.upload_request_querier.get_upload_request_by_id(
            id=request_id
        )
        if existing is None:
            raise AppException.not_found("Upload request not found")
        if self._status_value(existing.status) != "pending":
            raise AppException.bad_request("Upload request is not pending")

        staged_photos = await self.list_request_photos(request_id)
        if not staged_photos:
            raise AppException.bad_request(
                "No staged photos found for this upload request"
            )

        not_transferred = [
            p
            for p in staged_photos
            if getattr(p, "transfer_status", "uploaded") != "uploaded"
        ]
        if not_transferred:
            raise AppException.bad_request(
                f"{len(not_transferred)} photo(s) have not finished uploading. "
                "Resume or remove them before approving."
            )

        finalized_storage_keys: list[str] = []
        created_photos: list[Photo] = []
        try:
            final_keys = await self._promote_all_to_final(
                event_id=existing.event_id,
                staged_photos=staged_photos,
                finalized_storage_keys=finalized_storage_keys,
            )
            for staged_photo, final_storage_key in zip(staged_photos, final_keys):
                created_photo = await self.photo_querier.create_photo(
                    photo_queries.CreatePhotoParams(
                        event_id=existing.event_id,
                        storage_key=final_storage_key,
                        taken_at=staged_photo.taken_at,
                        day_number=staged_photo.day_number,
                        visibility=staged_photo.visibility,
                        source=getattr(staged_photo, "source", "drive"),
                    )
                )
                if created_photo is None:
                    raise AppException.internal_error("Failed to finalize staged photo")
                created_photos.append(created_photo)
                updated_photo = await self.upload_request_photo_querier.update_upload_request_photo_approval(
                    id=staged_photo.id,
                    status="approved",
                    final_storage_key=final_storage_key,
                )
                if updated_photo is None:
                    raise AppException.internal_error(
                        "Failed to update staged photo approval state"
                    )

            upload_request = await self.upload_request_querier.approve_upload_request(
                id=request_id,
                approved_by=approved_by.id,
            )
            if upload_request is None:
                raise AppException.internal_error("Failed to approve upload request")
        except Exception:
            await self._cleanup_finalized_objects(finalized_storage_keys)
            raise

        return upload_request, staged_photos, finalized_storage_keys, created_photos

    async def _promote_all_to_final(
        self,
        *,
        event_id: uuid.UUID,
        staged_photos: Sequence[UploadRequestPhoto],
        finalized_storage_keys: list[str],
    ) -> list[str]:
        """Copy staged objects to their final keys, several at a time.

        One-by-one copies made approving a few hundred photos take tens of
        seconds inside a single request. S3 copies are independent, so they
        run concurrently; DB writes stay sequential on the request's
        connection. Every key that was copied is appended to
        ``finalized_storage_keys``, in input order (even when another copy
        fails), so the caller's cleanup still removes it.
        """
        semaphore = asyncio.Semaphore(self._promote_concurrency)

        async def promote(staged_photo: UploadRequestPhoto) -> str:
            async with semaphore:
                final_key = await self.staged_upload_storage.promote_to_final(
                    event_id=event_id,
                    photo_id=staged_photo.id,
                    file_name=staged_photo.file_name,
                    staging_storage_key=staged_photo.staging_storage_key,
                )
                if getattr(staged_photo, "source", "drive") == "direct":
                    await self._ensure_promoted_photo(final_key, staged_photo)
                return final_key

        results = await asyncio.gather(
            *(promote(p) for p in staged_photos), return_exceptions=True
        )
        keys = [r for r in results if isinstance(r, str)]
        finalized_storage_keys.extend(keys)
        for result in results:
            if isinstance(result, BaseException):
                raise result
        return keys

    async def _ensure_promoted_photo(
        self, final_key: str, staged_photo: UploadRequestPhoto
    ) -> None:
        """Refuse a direct upload that stopped being a photo, or grew past the
        size limit, after its confirm.

        Its upload URL still works for a while after the confirm, so the staged
        object can have been overwritten since. Only the server can write the
        final key, so the copy is what gets checked: it cannot change any more.
        """
        stat = await self.staged_upload_storage.stat_staging_object(final_key)
        if stat is None or stat.size > self._max_photo_size_bytes:
            problem = "is now over the maximum allowed size"
        elif await self.staged_upload_storage.photo_type(final_key) is None:
            problem = "is not a photo any more"
        else:
            return
        await self._delete_staged_keys_best_effort([final_key])
        raise AppException.bad_request(
            f"{staged_photo.file_name} was changed after it was uploaded and "
            f"{problem}. Reject this upload."
        )

    async def _reject_request_without_side_effects(
        self,
        *,
        request_id: uuid.UUID,
        approved_by: StaffUser,
        reason: str | None,
    ) -> tuple[UploadRequest, list[UploadRequestPhoto], list[UploadRequestPhoto]]:
        existing = await self.upload_request_querier.get_upload_request_by_id(
            id=request_id
        )
        if existing is None:
            raise AppException.not_found("Upload request not found")
        if self._status_value(existing.status) != "pending":
            raise AppException.bad_request("Upload request is not pending")

        upload_request = await self.upload_request_querier.reject_upload_request(
            id=request_id,
            approved_by=approved_by.id,
            rejection_reason=reason,
        )
        if upload_request is None:
            raise AppException.internal_error("Failed to reject upload request")

        staged_photos = await self.list_request_photos(request_id)
        rejected_photos: list[UploadRequestPhoto] = []
        async for staged_photo in self.upload_request_photo_querier.update_upload_request_photo_status_by_upload_request_id(
            upload_request_id=request_id,
            status="rejected",
        ):
            rejected_photos.append(staged_photo)

        return upload_request, rejected_photos, staged_photos

    def _ensure_request_access(
        self,
        *,
        current_staff_user: StaffUser,
        upload_request: UploadRequest,
    ) -> None:
        if upload_request.requested_by == current_staff_user.id:
            return
        if self._role_value(current_staff_user.role) in (
            StaffRole.MULTI_TEAM_LEAD.value,
            StaffRole.ADMIN.value,
        ):
            return
        raise AppException.forbidden(
            "You are not allowed to access this upload request"
        )

    async def _ensure_photo_access(
        self, photo: UploadRequestPhoto, current_staff_user: StaffUser
    ) -> None:
        upload_request = await self.upload_request_querier.get_upload_request_by_id(
            id=photo.upload_request_id
        )
        if upload_request is None:
            raise AppException.not_found("Upload request not found")
        self._ensure_request_access(
            current_staff_user=current_staff_user,
            upload_request=upload_request,
        )

    def _ensure_group_access(
        self,
        *,
        current_staff_user: StaffUser,
        upload_group: UploadRequestGroup,
    ) -> None:
        if upload_group.requested_by == current_staff_user.id:
            return
        if self._role_value(current_staff_user.role) in (
            StaffRole.MULTI_TEAM_LEAD.value,
            StaffRole.ADMIN.value,
        ):
            return
        raise AppException.forbidden(
            "You are not allowed to access this upload request group"
        )

    def _ensure_group_is_pending(
        self,
        group: UploadRequestGroup,
    ) -> None:
        if self._status_value(group.status) != "pending":
            raise AppException.bad_request("Upload request group is not pending")

    def _ensure_group_import_completed(
        self,
        group: UploadRequestGroup,
    ) -> None:
        if group.processing_status != "completed":
            raise AppException.bad_request(
                "Upload request group import is not completed"
            )

    def _ensure_group_import_finished(
        self,
        group: UploadRequestGroup,
    ) -> None:
        """Completed or stopped: a stopped import keeps its saved photos, and
        rejecting the group is how staff throw them away."""
        if group.processing_status not in self._import_finished_statuses:
            raise AppException.bad_request(
                "Upload request group import is still running"
            )

    def _ensure_all_requests_are_pending(
        self,
        requests: Sequence[UploadRequestDetails],
    ) -> None:
        if not requests:
            raise AppException.bad_request("No upload requests found for this group")

        for request_details in requests:
            if self._status_value(request_details.request.status) != "pending":
                raise AppException.bad_request(
                    "Upload request group contains non-pending requests"
                )

    def defer_events(self) -> None:
        """Hold the events published from now on until
        publish_deferred_events. For a caller that commits later: a worker
        reading an event (photo.process) must find the rows it names, so the
        event can only go out once they are committed."""
        self._deferred_events = []

    async def publish_deferred_events(self) -> None:
        """Send the held events, after the caller committed."""
        events, self._deferred_events = self._deferred_events or [], None
        for subject, payload in events:
            await self._publish_event(subject=subject, payload=payload)

    async def _publish_event(
        self,
        *,
        subject: NatsSubjects,
        payload: dict[str, object],
    ) -> None:
        if self._deferred_events is not None:
            self._deferred_events.append((subject, payload))
            return
        try:
            await NatsClient.js_publish(subject, json.dumps(payload).encode("utf-8"))
        except Exception as exc:
            logger.warning(
                "Failed to publish upload request event %s: %s", subject.value, exc
            )

    async def _audit(self, event_type: AuditEventType, **metadata: object) -> None:
        if self.audit_service is not None:
            await self.audit_service.create_record(
                event_type=event_type,
                metadata={k: str(v) for k, v in metadata.items()},
            )

    async def _publish_photo_process_events(self, photos: list[Photo]) -> None:
        for photo in photos:
            await self._publish_event(
                subject=NatsSubjects.PHOTO_PROCESS,
                payload={
                    "photo_id": str(photo.id),
                    "image_ref": photo.storage_key,
                    "event_id": str(photo.event_id),
                },
            )
        if photos:
            logger.info("Published %d photo process events", len(photos))

    async def _publish_drive_sync_events(
        self,
        staged_photos: list[UploadRequestPhoto],
        created_photos: list[Photo],
    ) -> None:
        # staged_photos and created_photos are built 1:1 in the same order by
        # _approve_request_without_side_effects (and accumulated in lockstep
        # across multiple calls for a group approval), so zipping them here
        # is safe. Only direct-uploaded photos get synced — Drive-imported
        # photos already live in Drive and syncing them back would be a
        # pointless round trip.
        count = 0
        for staged_photo, created_photo in zip(staged_photos, created_photos):
            if getattr(staged_photo, "source", "drive") != "direct":
                continue
            await self._publish_event(
                subject=NatsSubjects.PHOTO_DRIVE_SYNC_REQUESTED,
                payload={
                    "photo_id": str(created_photo.id),
                    "event_id": str(created_photo.event_id),
                    "storage_key": created_photo.storage_key,
                    "file_name": staged_photo.file_name,
                    "mime_type": staged_photo.mime_type,
                },
            )
            count += 1
        if count:
            logger.info("Published %d Drive sync events", count)

    _SKIPPED_FILES_SHOWN = 20

    @classmethod
    def _skipped_files_message(
        cls, skipped: Sequence[_SkippedDrivePhoto]
    ) -> str | None:
        """What the import left out, for the staff app; None when nothing was."""
        if not skipped:
            return None
        shown = "; ".join(
            f"{item.file_name}: {item.reason}"
            for item in skipped[: cls._SKIPPED_FILES_SHOWN]
        )
        more = len(skipped) - cls._SKIPPED_FILES_SHOWN
        suffix = f"; and {more} more" if more > 0 else ""
        return f"{len(skipped)} file(s) could not be imported: {shown}{suffix}"

    async def _mark_group_import_failed(
        self,
        *,
        group_id: uuid.UUID,
        total_photo_count: int,
        batch_count: int,
        processed_photo_count: int,
        failed_photo_count: int,
        error_message: str,
    ) -> UploadRequestGroup | None:
        return await self.upload_request_group_querier.fail_upload_request_group_processing(
            upload_request_group_queries.FailUploadRequestGroupProcessingParams(
                id=group_id,
                total_photo_count=total_photo_count,
                batch_count=batch_count,
                processed_photo_count=processed_photo_count,
                failed_photo_count=failed_photo_count,
                error_message=error_message,
            )
        )

    async def create_upload(
        self,
        *,
        event_id: uuid.UUID,
        folder_id: str | None,
        photos: Sequence[UploadPhotoInput],
        visibility: str,
        day_number: int | None,
        requested_by: StaffUser,
    ) -> UploadRequestDetails | UploadRequestGroupDetails:
        if folder_id is not None:
            return await self.create_group_from_folder(
                event_id=event_id,
                folder_id=folder_id,
                visibility=visibility,
                day_number=day_number,
                requested_by=requested_by,
            )
        return await self.create_request(
            event_id=event_id,
            photos=photos,
            requested_by=requested_by,
        )

    async def create_request(
        self,
        *,
        event_id: uuid.UUID,
        photos: Sequence[UploadPhotoInput],
        requested_by: StaffUser,
    ) -> UploadRequestDetails:
        access_token = await self.staff_drive_service.get_access_token_for_staff_user(
            requested_by.id
        )
        details = await self._create_request_with_access_token(
            event_id=event_id,
            photos=photos,
            requested_by=requested_by,
            access_token=access_token,
        )
        if details is None:  # only when skipping files, which this path does not
            raise AppException.internal_error("Failed to create upload request")
        return details

    async def create_group_from_folder(
        self,
        *,
        event_id: uuid.UUID,
        folder_id: str,
        visibility: str,
        day_number: int | None,
        requested_by: StaffUser,
        recursive: bool = False,
        auto_approve: bool = False,
        use_api_key: bool = False,
    ) -> UploadRequestGroupDetails:
        if use_api_key:
            self._require_api_key()
        else:
            await self.staff_drive_service.get_access_token_for_staff_user(
                requested_by.id
            )
        options = _DriveImportOptions(
            visibility=visibility,
            day_number=day_number,
            recursive=recursive,
            auto_approve=auto_approve,
            use_api_key=use_api_key,
        )
        try:
            upload_group = (
                await self.upload_request_group_querier.create_upload_request_group(
                    upload_request_group_queries.CreateUploadRequestGroupParams(
                        event_id=event_id,
                        folder_id=folder_id,
                        requested_by=requested_by.id,
                        total_photo_count=0,
                        batch_count=0,
                        source="drive",
                        processing_status="pending",
                        import_options=options.as_json(),
                    )
                )
            )
        except IntegrityError as exc:
            self._raise_integrity_error(exc)
        if upload_group is None:
            raise AppException.internal_error("Failed to create upload request group")

        await self._publish_group_import(upload_group, options)
        return UploadRequestGroupDetails(group=upload_group, requests=[])

    def _group_import_message(
        self, upload_group: UploadRequestGroup, options: "_DriveImportOptions"
    ) -> dict[str, object]:
        """The message that asks the import worker to import the group's folder."""
        if upload_group.folder_id is None:
            raise AppException.internal_error("Upload group has no folder")
        return UploadGroupImportRequestedEvent(
            group_id=upload_group.id,
            event_id=upload_group.event_id,
            folder_id=upload_group.folder_id,
            requested_by=upload_group.requested_by,
            visibility=options.visibility,
            day_number=options.day_number,
            recursive=options.recursive,
            auto_approve=options.auto_approve,
            use_api_key=options.use_api_key,
            submitted_at=datetime.now(timezone.utc),
        ).model_dump(mode="json")

    async def _publish_group_import(
        self, upload_group: UploadRequestGroup, options: "_DriveImportOptions"
    ) -> None:
        await self._publish_event(
            subject=NatsSubjects.STAFF_UPLOAD_GROUP_IMPORT_REQUESTED,
            payload=self._group_import_message(upload_group, options),
        )

    async def resume_group_import(
        self,
        *,
        group_id: uuid.UUID,
        current_staff_user: StaffUser,
    ) -> UploadRequestGroupDetails:
        """Start a stopped Drive import again. It goes on after the batches it
        saved, as the original requester, with the same options."""
        group = await self.upload_request_group_querier.get_upload_request_group_by_id(
            id=group_id
        )
        if group is None:
            raise AppException.not_found("Upload request group not found")
        self._ensure_group_access(
            current_staff_user=current_staff_user,
            upload_group=group,
        )
        if not self.can_resume_import(group):
            raise AppException.bad_request("Only a stopped Drive import can be resumed")
        queued = (
            await self.upload_request_group_querier.queue_upload_request_group_resume(
                id=group_id
            )
        )
        if queued is None:  # resumed, approved or rejected in the meantime
            raise AppException.conflict("This import was already resumed")
        options = _DriveImportOptions.from_json(queued.import_options)
        if options is None:  # can_resume_import checked them
            raise AppException.internal_error("Upload group has no import options")
        try:
            await NatsClient.js_publish(
                NatsSubjects.STAFF_UPLOAD_GROUP_IMPORT_REQUESTED,
                json.dumps(self._group_import_message(queued, options)).encode(),
            )
        except Exception as exc:
            # Raising rolls the request back: the group stays stopped, and the
            # button stays there to try again.
            logger.warning("Could not resume import of group %s: %s", group_id, exc)
            raise AppException.queue_error(
                "Could not start the import again, try in a minute"
            ) from exc
        return await self.get_group_details(
            group_id=group_id,
            current_staff_user=current_staff_user,
            include_photos=False,
        )

    @staticmethod
    def can_resume_import(group: UploadRequestGroup) -> bool:
        return (
            group.source == "drive"
            and group.processing_status == "failed"
            and UploadRequestsService._status_value(group.status) == "pending"
            and _DriveImportOptions.from_json(group.import_options) is not None
        )

    async def create_direct_group(
        self,
        *,
        event_id: uuid.UUID,
        requested_by: StaffUser,
    ) -> UploadRequestGroup:
        try:
            upload_group = (
                await self.upload_request_group_querier.create_upload_request_group(
                    upload_request_group_queries.CreateUploadRequestGroupParams(
                        event_id=event_id,
                        folder_id=None,
                        requested_by=requested_by.id,
                        total_photo_count=0,
                        batch_count=0,
                        source="direct",
                        processing_status="completed",
                        import_options=None,
                    )
                )
            )
        except IntegrityError as exc:
            self._raise_integrity_error(exc)
        if upload_group is None:
            raise AppException.internal_error("Failed to create upload group")
        return upload_group

    async def register_direct_batch(
        self,
        *,
        group_id: uuid.UUID,
        files: Sequence[DirectFileInput],
        requested_by: StaffUser,
    ) -> list[tuple[UploadRequestPhoto, str]]:
        if not files:
            raise AppException.bad_request("At least one file is required")
        if len(files) > settings.DIRECT_UPLOAD_MAX_BATCH_SIZE:
            raise AppException.bad_request(
                f"A batch can contain at most {settings.DIRECT_UPLOAD_MAX_BATCH_SIZE} files"
            )
        for file in files:
            if file.mime_type not in self._allowed_mime_types:
                raise AppException.image_format_error(
                    f"Unsupported image format: {file.mime_type}"
                )
            if file.size_bytes <= 0 or file.size_bytes > self._max_photo_size_bytes:
                raise AppException.bad_request(
                    f"{file.file_name} exceeds maximum allowed size"
                )

        group = await self.upload_request_group_querier.get_upload_request_group_by_id(
            id=group_id
        )
        if group is None:
            raise AppException.not_found("Upload group not found")
        self._ensure_group_access(current_staff_user=requested_by, upload_group=group)

        upload_request = await self.upload_request_querier.create_upload_request(
            upload_request_queries.CreateUploadRequestParams(
                event_id=group.event_id,
                group_id=group_id,
                drive_file_id=None,
                requested_by=requested_by.id,
                photo_count=len(files),
                source="direct",
            )
        )
        if upload_request is None:
            raise AppException.internal_error("Failed to create upload request")

        results: list[tuple[UploadRequestPhoto, str]] = []
        for file in files:
            photo_id = uuid.uuid4()
            (
                storage_key,
                presigned_url,
            ) = await self.staged_upload_storage.create_presigned_staging_upload(
                upload_request_id=upload_request.id,
                photo_id=photo_id,
                file_name=file.file_name,
                expires_seconds=settings.DIRECT_UPLOAD_PRESIGN_EXPIRES_SECONDS,
            )
            created_photo = await self.upload_request_photo_querier.create_direct_upload_request_photo(
                upload_request_photo_queries.CreateDirectUploadRequestPhotoParams(
                    upload_request_id=upload_request.id,
                    file_name=file.file_name,
                    mime_type=file.mime_type,
                    size_bytes=file.size_bytes,
                    staging_storage_key=storage_key,
                    taken_at=file.taken_at,
                    day_number=file.day_number,
                    visibility=file.visibility,
                )
            )
            if created_photo is None:
                raise AppException.internal_error("Failed to register upload photo")
            results.append((created_photo, presigned_url))

        await self.upload_request_group_querier.increment_upload_request_group_counts(
            id=group_id,
            total_photo_count=len(files),
        )

        return results

    async def confirm_direct_upload(
        self,
        *,
        photo_id: uuid.UUID,
        requested_by: StaffUser,
    ) -> UploadRequestPhoto:
        photo = await self.upload_request_photo_querier.get_upload_request_photo_by_id(
            id=photo_id
        )
        if photo is None:
            raise AppException.not_found("Upload photo not found")
        await self._ensure_photo_access(photo, requested_by)

        stat = await self.staged_upload_storage.stat_staging_object(
            photo.staging_storage_key
        )
        if stat is None:
            failed = await self.upload_request_photo_querier.fail_upload_request_photo_transfer(
                id=photo_id
            )
            if failed is None:
                raise AppException.internal_error("Failed to mark upload as failed")
            raise AppException.bad_request(
                "Upload did not complete — file not found in storage. Retry the upload."
            )

        # Nor does it sign the length: the size declared at registration says
        # nothing about what was sent.
        if stat.size > self._max_photo_size_bytes:
            await self.upload_request_photo_querier.fail_upload_request_photo_transfer(
                id=photo_id
            )
            raise AppException.bad_request(
                f"{photo.file_name} exceeds maximum allowed size"
            )

        # The presigned PUT doesn't sign the type: the uploader chose it. So the
        # file's first bytes are checked as well.
        photo_type = await self.staged_upload_storage.photo_type(
            photo.staging_storage_key
        )
        if photo_type is None:
            await self.upload_request_photo_querier.fail_upload_request_photo_transfer(
                id=photo_id
            )
            raise AppException.bad_request(
                "Only JPEG, PNG, HEIC and WebP photos can be uploaded."
            )

        confirmed = await self.upload_request_photo_querier.confirm_upload_request_photo_transfer(
            id=photo_id,
            size_bytes=stat.size,
            mime_type=photo_type,
        )
        if confirmed is None:
            raise AppException.internal_error("Failed to confirm upload")

        if settings.AUTO_APPROVE:
            await self._maybe_auto_approve_group(
                upload_request_id=confirmed.upload_request_id,
                approved_by=requested_by,
            )

        return confirmed

    async def _pending_request_ids(self, group_id: uuid.UUID) -> list[uuid.UUID]:
        requests = self.upload_request_querier.list_upload_requests_by_group_id(
            group_id=group_id
        )
        return [
            req.id
            async for req in requests
            if self._status_value(req.status) == "pending"
        ]

    async def _all_uploaded(self, request_ids: list[uuid.UUID]) -> bool:
        async for photo in self.upload_request_photo_querier.list_upload_request_photos_by_upload_request_ids(
            dollar_1=request_ids
        ):
            if getattr(photo, "transfer_status", "uploaded") != "uploaded":
                return False
        return True

    async def _maybe_auto_approve_group(
        self,
        *,
        upload_request_id: uuid.UUID,
        approved_by: StaffUser,
    ) -> None:
        upload_request = await self.upload_request_querier.get_upload_request_by_id(
            id=upload_request_id
        )
        if upload_request is None or upload_request.group_id is None:
            return
        group_id = upload_request.group_id
        # Files are confirmed several at a time. Without the lock, the last two
        # would each see the other as missing and neither would approve.
        group = await self.upload_request_group_querier.lock_upload_request_group(
            id=group_id
        )
        if group is None:
            return
        # Read again: whoever held the lock may have approved it.
        upload_request = await self.upload_request_querier.get_upload_request_by_id(
            id=upload_request_id
        )
        if (
            upload_request is None
            or self._status_value(upload_request.status) != "pending"
        ):
            return

        # A batch added after the group was approved is approved on its own.
        late_batch = self._status_value(group.status) == "approved"
        request_ids = (
            [upload_request_id]
            if late_batch
            else await self._pending_request_ids(group_id)
        )
        if not request_ids or not await self._all_uploaded(request_ids):
            return

        try:
            # In a savepoint: a failure is only logged here, and the confirm this
            # runs in still commits. Without it, a group that fails half way (a
            # file refused at promotion) would keep its first batches approved.
            async with self.upload_request_querier._conn.begin_nested():
                if late_batch:
                    self._ensure_group_access(
                        current_staff_user=approved_by, upload_group=group
                    )
                    await self.approve_request(
                        request_id=upload_request_id, approved_by=approved_by
                    )
                else:
                    await self.approve_group(
                        group_id=group_id, approved_by=approved_by
                    )
            logger.info("auto_approve: group %s approved automatically", group_id)
        except Exception:
            logger.exception("auto_approve: failed to auto-approve group %s", group_id)

    async def fail_direct_upload(
        self,
        *,
        photo_id: uuid.UUID,
        requested_by: StaffUser,
    ) -> UploadRequestPhoto:
        photo = await self.upload_request_photo_querier.get_upload_request_photo_by_id(
            id=photo_id
        )
        if photo is None:
            raise AppException.not_found("Upload photo not found")
        await self._ensure_photo_access(photo, requested_by)

        failed = (
            await self.upload_request_photo_querier.fail_upload_request_photo_transfer(
                id=photo_id
            )
        )
        if failed is None:
            raise AppException.internal_error("Failed to mark upload as failed")
        return failed

    async def resume_direct_group(
        self,
        *,
        group_id: uuid.UUID,
        requested_by: StaffUser,
    ) -> list[tuple[UploadRequestPhoto, str]]:
        group = await self.upload_request_group_querier.get_upload_request_group_by_id(
            id=group_id
        )
        if group is None:
            raise AppException.not_found("Upload group not found")
        self._ensure_group_access(current_staff_user=requested_by, upload_group=group)

        request_ids: list[uuid.UUID] = []
        async for req in self.upload_request_querier.list_upload_requests_by_group_id(
            group_id=group_id
        ):
            request_ids.append(req.id)

        results: list[tuple[UploadRequestPhoto, str]] = []
        async for photo in self.upload_request_photo_querier.list_upload_request_photos_by_upload_request_ids(
            dollar_1=request_ids
        ):
            if getattr(photo, "transfer_status", "uploaded") not in (
                "pending_upload",
                "failed",
            ):
                continue
            (
                storage_key,
                presigned_url,
            ) = await self.staged_upload_storage.create_presigned_staging_upload(
                upload_request_id=photo.upload_request_id,
                photo_id=photo.id,
                file_name=photo.file_name,
                expires_seconds=settings.DIRECT_UPLOAD_PRESIGN_EXPIRES_SECONDS,
            )
            reset_photo = await self.upload_request_photo_querier.reset_upload_request_photo_transfer_to_pending(
                id=photo.id
            )
            if reset_photo is None:
                continue
            results.append((reset_photo, presigned_url))

        return results

    @staticmethod
    def _require_api_key() -> str:
        if not settings.GOOGLE_API_KEY:
            raise AppException.bad_request(
                "GOOGLE_API_KEY is not configured on the server"
            )
        return settings.GOOGLE_API_KEY

    async def process_group_import(  # noqa: C901
        self,
        *,
        group_id: uuid.UUID,
        visibility: str,
        day_number: int | None,
        recursive: bool = False,
        use_api_key: bool = False,
        checkpoint: Callable[[], Awaitable[None]] | None = None,
    ) -> UploadRequestGroupDetails | None:
        """Import a Drive folder into the group, one request per batch of photos.

        ``checkpoint`` commits the work so far. The worker passes one, so each
        batch is saved as soon as it is staged: progress shows while the import
        runs, and a restart resumes after the last saved batch instead of
        starting over (a group left "running" is picked up again, skipping the
        files it already has). Without it everything stays in the caller's
        transaction.
        """

        async def save() -> None:
            if checkpoint is not None:
                await checkpoint()

        upload_group = await self.upload_request_group_querier.start_upload_request_group_processing(
            id=group_id
        )
        if upload_group is None:
            existing_group = (
                await self.upload_request_group_querier.get_upload_request_group_by_id(
                    id=group_id
                )
            )
            if existing_group is None:
                logger.warning("Upload request group %s not found for import", group_id)
                return None
            if existing_group.processing_status in self._import_finished_statuses:
                return UploadRequestGroupDetails(group=existing_group, requests=[])
            logger.info(
                "Upload request group %s is already being processed with status %s",
                group_id,
                existing_group.processing_status,
            )
            return None

        requested_by = (
            await self.staff_drive_service.staff_user_querier.get_staff_user_by_id(
                id=upload_group.requested_by
            )
        )
        if requested_by is None:
            await self._mark_group_import_failed(
                group_id=group_id,
                total_photo_count=0,
                batch_count=0,
                processed_photo_count=0,
                failed_photo_count=0,
                error_message="Staff user not found for upload group import",
            )
            return None

        await save()  # the group shows as "running" right away

        created_requests: list[UploadRequestDetails] = []
        photo_inputs: list[UploadPhotoInput] = []
        skipped: list[_SkippedDrivePhoto] = []
        try:
            if use_api_key:
                access_token = GoogleDriveClient.api_key_credential(
                    self._require_api_key()
                )
            else:
                access_token = (
                    await self.staff_drive_service.get_access_token_for_staff_user(
                        requested_by.id
                    )
                )
            if upload_group.folder_id is None:
                raise AppException.bad_request("Upload group has no folder_id")
            folder_files = await GoogleDriveClient.list_folder_files(
                access_token=access_token,
                folder_id=upload_group.folder_id,
                recursive=recursive,
            )
            folder_files = sorted(
                folder_files, key=lambda file: (file.name.lower(), file.id)
            )
            photo_inputs = [
                UploadPhotoInput(
                    drive_file_id=file.id,
                    taken_at=None,
                    day_number=day_number,
                    visibility=visibility,
                )
                for file in folder_files
                if self._is_supported_image(file)
            ]
            if not photo_inputs:
                await self._mark_group_import_failed(
                    group_id=group_id,
                    total_photo_count=0,
                    batch_count=0,
                    processed_photo_count=0,
                    failed_photo_count=0,
                    error_message="Selected Google Drive folder does not contain valid images",
                )
                return await self.get_group_details(
                    group_id=group_id,
                    current_staff_user=requested_by,
                )

            # Batches saved by an earlier, interrupted run of this import.
            created_requests = await self._list_group_requests(group_id)
            already_imported = {
                photo.drive_file_id
                for details in created_requests
                for photo in details.photos
                if photo.drive_file_id is not None
            }
            if created_requests:
                logger.info(
                    "Resuming import of upload group %s: %d photo(s) already saved",
                    group_id,
                    len(already_imported),
                )
            # The listing already carries name, type and size: no need to ask
            # Drive again for each file.
            metadata_by_file_id = {file.id: file for file in folder_files}
            remaining_inputs = [
                photo
                for photo in photo_inputs
                if photo.drive_file_id not in already_imported
            ]
            photo_batches = self._chunk_photo_inputs(
                remaining_inputs, self._max_request_batch_size
            )
            batch_count = len(created_requests) + len(photo_batches)
            processed_photo_count = sum(
                len(details.photos) for details in created_requests
            )
            await self.upload_request_group_querier.update_upload_request_group_import_progress(
                upload_request_group_queries.UpdateUploadRequestGroupImportProgressParams(
                    id=group_id,
                    total_photo_count=len(photo_inputs),
                    batch_count=batch_count,
                    processed_photo_count=processed_photo_count,
                    failed_photo_count=0,
                )
            )
            await save()

            for batch in photo_batches:
                # A file deleted or unshared during the import is left out and
                # listed; it does not stop the others.
                request_details = await self._create_request_with_access_token(
                    event_id=upload_group.event_id,
                    photos=batch,
                    requested_by=requested_by,
                    access_token=access_token,
                    group_id=upload_group.id,
                    publish_event=False,
                    metadata_by_file_id=metadata_by_file_id,
                    skipped_out=skipped,
                )
                if request_details is not None:
                    created_requests.append(request_details)
                    processed_photo_count += len(request_details.photos)
                await self.upload_request_group_querier.update_upload_request_group_import_progress(
                    upload_request_group_queries.UpdateUploadRequestGroupImportProgressParams(
                        id=group_id,
                        total_photo_count=len(photo_inputs),
                        batch_count=batch_count,
                        processed_photo_count=processed_photo_count,
                        failed_photo_count=len(skipped),
                    )
                )
                await save()

            if not created_requests:
                await self._mark_group_import_failed(
                    group_id=group_id,
                    total_photo_count=len(photo_inputs),
                    batch_count=0,
                    processed_photo_count=0,
                    failed_photo_count=len(skipped),
                    error_message=self._skipped_files_message(skipped)
                    or "No photo could be imported",
                )
                return None

            completed_group = await self.upload_request_group_querier.complete_upload_request_group_processing(
                upload_request_group_queries.CompleteUploadRequestGroupProcessingParams(
                    id=group_id,
                    total_photo_count=len(photo_inputs),
                    batch_count=len(created_requests),
                    processed_photo_count=processed_photo_count,
                    failed_photo_count=len(skipped),
                    error_message=self._skipped_files_message(skipped),
                )
            )
            if completed_group is None:
                raise AppException.internal_error(
                    "Failed to complete upload group import"
                )

            for request_details in created_requests:
                await self._publish_event(
                    subject=NatsSubjects.STAFF_UPLOAD_REQUEST_CREATED,
                    payload={
                        "upload_request_id": str(request_details.request.id),
                        "event_id": str(request_details.request.event_id),
                        "requested_by": str(requested_by.id),
                        "photo_count": request_details.request.photo_count,
                        "group_id": str(upload_group.id),
                    },
                )

            await self._publish_event(
                subject=NatsSubjects.STAFF_UPLOAD_GROUP_CREATED,
                payload={
                    "group_id": str(completed_group.id),
                    "event_id": str(completed_group.event_id),
                    "requested_by": str(requested_by.id),
                    "total_photo_count": completed_group.total_photo_count,
                    "batch_count": completed_group.batch_count,
                },
            )
            return UploadRequestGroupDetails(
                group=completed_group, requests=created_requests
            )
        except Exception as exc:
            # Keep the batches already saved: sending the import again resumes
            # after them instead of downloading everything a second time.
            saved_count = sum(len(details.photos) for details in created_requests)
            await self._mark_group_import_failed(
                group_id=group_id,
                total_photo_count=len(photo_inputs),
                batch_count=len(created_requests),
                processed_photo_count=saved_count,
                failed_photo_count=len(photo_inputs) - saved_count,
                error_message=(
                    f"Stopped after {saved_count} of {len(photo_inputs)} photos, "
                    f"which are kept: {exc}"
                ),
            )
            logger.exception("Failed to import upload request group %s", group_id)
            return None

    async def get_request_details(
        self,
        *,
        request_id: uuid.UUID,
        current_staff_user: StaffUser,
    ) -> UploadRequestDetails:
        upload_request = await self.upload_request_querier.get_upload_request_by_id(
            id=request_id
        )
        if upload_request is None:
            raise AppException.not_found("Upload request not found")
        self._ensure_request_access(
            current_staff_user=current_staff_user,
            upload_request=upload_request,
        )
        return UploadRequestDetails(
            request=upload_request,
            photos=await self.list_request_photos(upload_request.id),
        )

    async def get_request_photo_preview(
        self,
        *,
        request_id: uuid.UUID,
        photo_id: uuid.UUID,
        current_staff_user: StaffUser,
    ) -> ObjectStream:
        upload_request = await self.upload_request_querier.get_upload_request_by_id(
            id=request_id
        )
        if upload_request is None:
            raise AppException.not_found("Upload request not found")
        self._ensure_request_access(
            current_staff_user=current_staff_user,
            upload_request=upload_request,
        )
        photo = await self.upload_request_photo_querier.get_upload_request_photo_by_id(
            id=photo_id
        )
        if photo is None or photo.upload_request_id != request_id:
            raise AppException.not_found("Upload request photo not found")
        storage_key = photo.final_storage_key or photo.staging_storage_key
        return await self.staged_upload_storage.get_preview(storage_key)

    async def list_requests(
        self,
        *,
        current_staff_user: StaffUser,
        scope: Literal["my", "all"],
        status: str | None,
    ) -> list[UploadRequestDetails]:
        if (
            scope == "all"
            and self._role_value(current_staff_user.role)
            not in (StaffRole.MULTI_TEAM_LEAD.value, StaffRole.ADMIN.value)
        ):
            raise AppException.forbidden("Multi team lead or admin access required")

        requested_by = current_staff_user.id if scope == "my" else None
        request_rows: list[UploadRequest] = []
        if requested_by is not None and status is not None:
            iterator = self.upload_request_querier.list_upload_requests_by_requester_and_status(
                requested_by=requested_by,
                status=status,
            )
        elif requested_by is not None:
            iterator = self.upload_request_querier.list_upload_requests_by_requester(
                requested_by=requested_by
            )
        elif status is not None:
            iterator = self.upload_request_querier.list_upload_requests_by_status(
                status=status
            )
        else:
            iterator = self.upload_request_querier.list_upload_requests()

        async for upload_request in iterator:
            request_rows.append(upload_request)

        photos_by_request_id = await self._list_request_photos_by_request_ids(
            [upload_request.id for upload_request in request_rows]
        )
        return [
            UploadRequestDetails(
                request=upload_request,
                photos=photos_by_request_id.get(upload_request.id, []),
            )
            for upload_request in request_rows
        ]

    async def list_request_photos(
        self,
        upload_request_id: uuid.UUID,
    ) -> list[UploadRequestPhoto]:
        photos: list[UploadRequestPhoto] = []
        async for photo in self.upload_request_photo_querier.list_upload_request_photos_by_upload_request_id(
            upload_request_id=upload_request_id
        ):
            photos.append(photo)
        return photos

    async def get_group_details(
        self,
        *,
        group_id: uuid.UUID,
        current_staff_user: StaffUser,
        include_photos: bool = True,
    ) -> UploadRequestGroupDetails:
        group = await self.upload_request_group_querier.get_upload_request_group_by_id(
            id=group_id
        )
        if group is None:
            raise AppException.not_found("Upload request group not found")
        self._ensure_group_access(
            current_staff_user=current_staff_user,
            upload_group=group,
        )

        requests: list[UploadRequest] = []
        async for (
            upload_request
        ) in self.upload_request_querier.list_upload_requests_by_group_id(
            group_id=group_id
        ):
            requests.append(upload_request)

        photos_by_request_id = (
            await self._list_request_photos_by_request_ids(
                [upload_request.id for upload_request in requests]
            )
            if include_photos
            else {}
        )
        return UploadRequestGroupDetails(
            group=group,
            requests=[
                UploadRequestDetails(
                    request=upload_request,
                    photos=photos_by_request_id.get(upload_request.id, []),
                )
                for upload_request in requests
            ],
        )

    async def list_groups(
        self,
        *,
        current_staff_user: StaffUser,
        scope: Literal["my", "all"],
        status: str | None,
    ) -> list[UploadRequestGroup]:
        if (
            scope == "all"
            and self._role_value(current_staff_user.role)
            not in (StaffRole.MULTI_TEAM_LEAD.value, StaffRole.ADMIN.value)
        ):
            raise AppException.forbidden("Multi team lead or admin access required")

        requested_by = current_staff_user.id if scope == "my" else None
        groups: list[UploadRequestGroup] = []
        if requested_by is not None and status is not None:
            iterator = self.upload_request_group_querier.list_upload_request_groups_by_requester_and_status(
                requested_by=requested_by,
                status=status,
            )
        elif requested_by is not None:
            iterator = self.upload_request_group_querier.list_upload_request_groups_by_requester(
                requested_by=requested_by
            )
        elif status is not None:
            iterator = (
                self.upload_request_group_querier.list_upload_request_groups_by_status(
                    status=status
                )
            )
        else:
            iterator = self.upload_request_group_querier.list_upload_request_groups()

        async for group in iterator:
            groups.append(group)

        return groups

    async def list_group_photos(
        self,
        *,
        group_id: uuid.UUID,
        current_staff_user: StaffUser,
    ) -> list[UploadRequestPhoto]:
        group_details = await self.get_group_details(
            group_id=group_id,
            current_staff_user=current_staff_user,
        )
        return [
            photo
            for request_details in group_details.requests
            for photo in request_details.photos
        ]

    async def approve_request(
        self,
        *,
        request_id: uuid.UUID,
        approved_by: StaffUser,
    ) -> UploadRequestDetails:
        (
            upload_request,
            staged_photos,
            finalized_storage_keys,
            created_photos,
        ) = await self._approve_request_without_side_effects(
            request_id=request_id,
            approved_by=approved_by,
        )
        try:
            await self.staff_notifications_service.create_notification(
                staff_user_id=upload_request.requested_by,
                type="upload_request_approved",
                payload={
                    "upload_request_id": str(upload_request.id),
                    "event_id": str(upload_request.event_id),
                    "photo_count": upload_request.photo_count,
                    "approved_by": str(approved_by.id),
                    "status": "approved",
                },
            )
            await self._delete_staging_objects_best_effort(staged_photos)
            await self._publish_event(
                subject=NatsSubjects.STAFF_UPLOAD_REQUEST_APPROVED,
                payload={
                    "upload_request_id": str(upload_request.id),
                    "event_id": str(upload_request.event_id),
                    "approved_by": str(approved_by.id),
                    "photo_count": upload_request.photo_count,
                },
            )
            await self._publish_photo_process_events(created_photos)
            await self._publish_drive_sync_events(staged_photos, created_photos)
            await self._audit(
                AuditEventType.UPLOAD_REQUEST_APPROVED,
                request_id=upload_request.id,
                approved_by=approved_by.id,
            )
        except Exception:
            await self._cleanup_finalized_objects(finalized_storage_keys)
            raise

        return UploadRequestDetails(
            request=upload_request,
            photos=await self.list_request_photos(request_id),
        )

    async def reject_request(
        self,
        *,
        request_id: uuid.UUID,
        approved_by: StaffUser,
        reason: str | None,
    ) -> UploadRequestDetails:
        (
            upload_request,
            rejected_photos,
            staged_photos,
        ) = await self._reject_request_without_side_effects(
            request_id=request_id,
            approved_by=approved_by,
            reason=reason,
        )
        await self.staff_notifications_service.create_notification(
            staff_user_id=upload_request.requested_by,
            type="upload_request_rejected",
            payload={
                "upload_request_id": str(upload_request.id),
                "event_id": str(upload_request.event_id),
                "photo_count": upload_request.photo_count,
                "approved_by": str(approved_by.id),
                "status": "rejected",
                "reason": reason,
            },
        )
        await self._publish_event(
            subject=NatsSubjects.STAFF_UPLOAD_REQUEST_REJECTED,
            payload={
                "upload_request_id": str(upload_request.id),
                "event_id": str(upload_request.event_id),
                "approved_by": str(approved_by.id),
                "photo_count": upload_request.photo_count,
                "reason": reason,
            },
        )
        await self._delete_staging_objects_best_effort(staged_photos)
        await self._audit(
            AuditEventType.UPLOAD_REQUEST_REJECTED,
            request_id=upload_request.id,
            approved_by=approved_by.id,
            reason=reason or "",
        )
        return UploadRequestDetails(request=upload_request, photos=rejected_photos)

    async def approve_group(
        self,
        *,
        group_id: uuid.UUID,
        approved_by: StaffUser,
    ) -> UploadRequestGroupDetails:
        group_details = await self.get_group_details(
            group_id=group_id,
            current_staff_user=approved_by,
        )
        self._ensure_group_is_pending(group_details.group)
        self._ensure_group_import_completed(group_details.group)
        pending_requests = group_details.requests
        self._ensure_all_requests_are_pending(pending_requests)

        approved_requests: list[UploadRequest] = []
        all_staged_photos: list[UploadRequestPhoto] = []
        all_created_photos: list[Photo] = []
        finalized_storage_keys: list[str] = []
        try:
            for request_details in pending_requests:
                (
                    approved_request,
                    staged_photos,
                    request_storage_keys,
                    created_photos,
                ) = await self._approve_request_without_side_effects(
                    request_id=request_details.request.id,
                    approved_by=approved_by,
                )
                approved_requests.append(approved_request)
                all_staged_photos.extend(staged_photos)
                all_created_photos.extend(created_photos)
                finalized_storage_keys.extend(request_storage_keys)

            upload_group = (
                await self.upload_request_group_querier.approve_upload_request_group(
                    id=group_id,
                    approved_by=approved_by.id,
                )
            )
            if upload_group is None:
                raise AppException.internal_error(
                    "Failed to approve upload request group"
                )

            for approved_request in approved_requests:
                await self.staff_notifications_service.create_notification(
                    staff_user_id=approved_request.requested_by,
                    type="upload_request_approved",
                    payload={
                        "upload_request_id": str(approved_request.id),
                        "event_id": str(approved_request.event_id),
                        "photo_count": approved_request.photo_count,
                        "approved_by": str(approved_by.id),
                        "status": "approved",
                    },
                )
                await self._publish_event(
                    subject=NatsSubjects.STAFF_UPLOAD_REQUEST_APPROVED,
                    payload={
                        "upload_request_id": str(approved_request.id),
                        "event_id": str(approved_request.event_id),
                        "approved_by": str(approved_by.id),
                        "photo_count": approved_request.photo_count,
                    },
                )

            await self._delete_staging_objects_best_effort(all_staged_photos)
            await self._publish_event(
                subject=NatsSubjects.STAFF_UPLOAD_GROUP_APPROVED,
                payload={
                    "group_id": str(upload_group.id),
                    "event_id": str(upload_group.event_id),
                    "approved_by": str(approved_by.id),
                    "total_photo_count": upload_group.total_photo_count,
                    "batch_count": upload_group.batch_count,
                },
            )
            await self._publish_photo_process_events(all_created_photos)
            await self._publish_drive_sync_events(all_staged_photos, all_created_photos)
            await self._audit(
                AuditEventType.UPLOAD_REQUEST_APPROVED,
                group_id=upload_group.id,
                approved_by=approved_by.id,
            )
        except Exception:
            await self._cleanup_finalized_objects(finalized_storage_keys)
            raise

        return await self.get_group_details(
            group_id=group_id,
            current_staff_user=approved_by,
        )

    async def reject_group(
        self,
        *,
        group_id: uuid.UUID,
        approved_by: StaffUser,
        reason: str | None,
    ) -> UploadRequestGroupDetails:
        group_details = await self.get_group_details(
            group_id=group_id,
            current_staff_user=approved_by,
        )
        self._ensure_group_is_pending(group_details.group)
        self._ensure_group_import_finished(group_details.group)
        pending_requests = group_details.requests
        self._ensure_all_requests_are_pending(pending_requests)

        rejected_requests: list[UploadRequest] = []
        all_staged_photos: list[UploadRequestPhoto] = []
        for request_details in pending_requests:
            (
                rejected_request,
                _rejected_photos,
                staged_photos,
            ) = await self._reject_request_without_side_effects(
                request_id=request_details.request.id,
                approved_by=approved_by,
                reason=reason,
            )
            rejected_requests.append(rejected_request)
            all_staged_photos.extend(staged_photos)

        upload_group = (
            await self.upload_request_group_querier.reject_upload_request_group(
                id=group_id,
                approved_by=approved_by.id,
                rejection_reason=reason,
            )
        )
        if upload_group is None:
            raise AppException.internal_error("Failed to reject upload request group")

        for rejected_request in rejected_requests:
            await self.staff_notifications_service.create_notification(
                staff_user_id=rejected_request.requested_by,
                type="upload_request_rejected",
                payload={
                    "upload_request_id": str(rejected_request.id),
                    "event_id": str(rejected_request.event_id),
                    "photo_count": rejected_request.photo_count,
                    "approved_by": str(approved_by.id),
                    "status": "rejected",
                    "reason": reason,
                },
            )
            await self._publish_event(
                subject=NatsSubjects.STAFF_UPLOAD_REQUEST_REJECTED,
                payload={
                    "upload_request_id": str(rejected_request.id),
                    "event_id": str(rejected_request.event_id),
                    "approved_by": str(approved_by.id),
                    "photo_count": rejected_request.photo_count,
                    "reason": reason,
                },
            )

        await self._delete_staging_objects_best_effort(all_staged_photos)
        await self._publish_event(
            subject=NatsSubjects.STAFF_UPLOAD_GROUP_REJECTED,
            payload={
                "group_id": str(upload_group.id),
                "event_id": str(upload_group.event_id),
                "approved_by": str(approved_by.id),
                "total_photo_count": upload_group.total_photo_count,
                "batch_count": upload_group.batch_count,
                "reason": reason,
            },
        )
        return await self.get_group_details(
            group_id=group_id,
            current_staff_user=approved_by,
        )
