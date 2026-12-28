import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

RemovalReason = Literal["looks", "privacy", "not_me", "other"]


class PhotoApprovalRequest(BaseModel):
    """"rejected" asks the team to remove the photo. The reason is optional
    because older apps do not send one."""

    decision: Literal["approved", "rejected"]
    reason: RemovalReason | None = None
    note: str | None = Field(default=None, max_length=300)

    @field_validator("note")
    @classmethod
    def _blank_note_is_none(cls, note: str | None) -> str | None:
        return (note or "").strip() or None

    @model_validator(mode="after")
    def _other_needs_a_note(self) -> "PhotoApprovalRequest":
        if self.reason == "other" and self.note is None:
            raise ValueError("Tell the team why you want the photo removed")
        return self


class BulkPhotoApprovalRequest(BaseModel):
    """Issue #146: decide several photos at once. Without photo_ids, every photo
    waiting for the member (in event_id if given)."""

    decision: Literal["approved", "rejected"]
    photo_ids: list[uuid.UUID] | None = Field(default=None, max_length=200)
    event_id: uuid.UUID | None = None
