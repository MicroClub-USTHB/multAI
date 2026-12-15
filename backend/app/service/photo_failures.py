"""The dead-letter queue of photos that failed every face-matching retry.

The photo worker adds a photo here when it gives up on it. It stays until a
team lead retries it (back into the face-matching queue) or removes it.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from app.core.exceptions import AppException
from app.core.logger import logger
from app.infra.nats import NatsClient, NatsSubjects
from app.service.photo_approval import PhotoApprovalService
from db.generated import models
from db.generated import photo_processing_dlq as dlq_queries
from db.generated.photo_processing_dlq import ListOpenPhotoDlqRow


class PhotoFailuresService:
    def __init__(
        self,
        *,
        dlq_querier: dlq_queries.AsyncQuerier,
        photo_approval_service: PhotoApprovalService,
    ) -> None:
        self._dlq = dlq_querier
        self._photo_approval = photo_approval_service

    async def list_open(
        self, *, limit: int, offset: int
    ) -> tuple[list[ListOpenPhotoDlqRow], int]:
        items = [
            row
            async for row in self._dlq.list_open_photo_dlq(limit=limit, offset=offset)
        ]
        total = await self._dlq.count_open_photo_dlq() or 0
        return items, total

    async def retry(
        self, failure_id: uuid.UUID, *, staff_id: uuid.UUID
    ) -> models.PhotoProcessingDlq:
        """Send the photo back into the face-matching queue."""
        entry = await self._resolve(failure_id, status="retried", staff_id=staff_id)
        payload: Any = entry.payload
        if isinstance(payload, str):
            payload = json.loads(payload)
        # Last, so a failed publish raises and rolls the resolve back: the
        # photo stays in the queue instead of being marked retried.
        await NatsClient.js_publish(
            NatsSubjects.PHOTO_PROCESS, json.dumps(payload).encode("utf-8")
        )
        logger.info("Photo %s sent back for face matching", entry.photo_id)
        return entry

    async def remove(
        self, failure_id: uuid.UUID, *, staff_id: uuid.UUID
    ) -> models.PhotoProcessingDlq:
        """Delete the photo for good."""
        entry = await self._resolve(failure_id, status="removed", staff_id=staff_id)
        await self._photo_approval.remove_photo(entry.photo_id)
        logger.info("Failed photo %s removed", entry.photo_id)
        return entry

    async def _resolve(
        self, failure_id: uuid.UUID, *, status: str, staff_id: uuid.UUID
    ) -> models.PhotoProcessingDlq:
        entry = await self._dlq.resolve_photo_dlq(
            id=failure_id, status=status, resolved_by=staff_id
        )
        if entry is not None:
            return entry
        if await self._dlq.get_photo_dlq(id=failure_id) is None:
            raise AppException.not_found("Failed photo not found")
        raise AppException.conflict("This photo was already handled")
