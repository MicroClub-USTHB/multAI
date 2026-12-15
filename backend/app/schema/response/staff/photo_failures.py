from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PhotoFailureItem(BaseModel):
    """A photo that failed every face-matching retry, waiting for a decision."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    photo_id: UUID
    event_id: UUID
    event_name: str
    error: str
    attempts: int
    created_at: datetime


class PhotoFailuresPage(BaseModel):
    items: list[PhotoFailureItem]
    total: int


class PhotoFailureDecision(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    photo_id: UUID
    status: str
