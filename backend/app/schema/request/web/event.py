import uuid
from typing import Literal, Optional
from pydantic import BaseModel, Field


class JoinEventRequest(BaseModel):
    event_code: str


class UpdateEventDetailsRequest(BaseModel):
    """Issue #143: what members see about an event besides its name and dates."""

    description: Optional[str] = Field(default=None, max_length=500)
    event_type: Literal["internal", "external"] = "internal"
    cover_photo_id: Optional[uuid.UUID] = None
