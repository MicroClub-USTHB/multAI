from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class EventProcessingProgress(BaseModel):
    """Where the photos of one event are, from the import to the face analysis."""

    event_id: UUID
    name: str
    # Photos on the server, and those still to copy from an import in progress.
    imported: int
    to_import: int
    # Photos the staff rejected are not analysed.
    rejected: int
    to_analyse: int
    analysed: int
    # Queued or being analysed right now.
    waiting: int
    failed: int
    faces: int
    analysed_last_10_min: int
    last_analysed_at: datetime | None
    # Photos of this event were analysed in the last ten minutes and some are left.
    is_analysing: bool


class ProcessingTotals(BaseModel):
    imported: int
    to_import: int
    to_analyse: int
    analysed: int
    waiting: int
    failed: int
    faces: int


class ProcessingProgressResponse(BaseModel):
    events: list[EventProcessingProgress]
    totals: ProcessingTotals
    # Photos analysed per minute, over the last ten minutes.
    rate_per_minute: float
    # At that rate, minutes until every waiting photo is analysed; None when
    # photos are waiting but none was analysed lately (stalled or not started).
    remaining_minutes: float | None
    import_requests_awaiting_review: int
    generated_at: datetime
