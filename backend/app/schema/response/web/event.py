import hashlib
from pydantic import BaseModel, ConfigDict, Field, computed_field
from datetime import datetime
import uuid
from typing import Optional


def event_logo_url(event_id: uuid.UUID, logo_key: Optional[str]) -> Optional[str]:
    """Public logo path (issue #143). The version changes with each new logo, so
    clients can cache it for a long time."""
    if not logo_key:
        return None
    version = hashlib.sha1(logo_key.encode()).hexdigest()[:10]
    return f"/events/{event_id}/logo?v={version}"


class _EventLook(BaseModel):
    """Fields every event carries for the redesigned apps (issue #143)."""

    id: uuid.UUID
    logo_key: Optional[str] = Field(default=None, exclude=True)
    logo_color: Optional[str] = None
    description: Optional[str] = None
    event_type: str = "internal"
    cover_photo_id: Optional[uuid.UUID] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def logo_url(self) -> Optional[str]:
        return event_logo_url(self.id, self.logo_key)


class EventResponse(_EventLook):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    event_code: str
    event_date: datetime
    end_date: Optional[datetime] = None
    status: str
    created_by: Optional[uuid.UUID] = None
    created_at: datetime
    archived_at: Optional[datetime] = None
    external_id: Optional[str] = None


class ParticipantResponse(BaseModel):
    """Data for a user who joined an event"""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    user_email: str
    joined_at: datetime


class UserEventResponse(_EventLook):
    """Data for an event a user has joined"""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    event_date: datetime
    end_date: Optional[datetime] = None
    status: str
    joined_at: datetime
    photo_count: int = 0


class JoinEventResponse(BaseModel):
    """Confirmation of a successful join"""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_id: uuid.UUID
    user_id: uuid.UUID
    joined_at: datetime
