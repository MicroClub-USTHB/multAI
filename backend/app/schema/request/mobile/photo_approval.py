import uuid
from typing import Literal

from pydantic import BaseModel, Field


class PhotoApprovalRequest(BaseModel):
    decision: Literal["approved", "rejected"]


class BulkPhotoApprovalRequest(BaseModel):
    """Issue #146: decide several photos at once. Without photo_ids, every photo
    waiting for the member (in event_id if given)."""

    decision: Literal["approved", "rejected"]
    photo_ids: list[uuid.UUID] | None = Field(default=None, max_length=200)
    event_id: uuid.UUID | None = None
