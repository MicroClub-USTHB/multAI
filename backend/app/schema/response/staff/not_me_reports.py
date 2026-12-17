from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotMeReportItem(BaseModel):
    """A member said a photo the matching gave them is not them."""

    model_config = ConfigDict(from_attributes=True)

    photo_id: UUID
    event_id: UUID
    event_name: str
    member_name: str | None
    # "own": a photo of them alone; "group": a group photo they were asked about.
    kind: str
    # Cosine distance of the match the member refused (smaller is closer; the
    # match threshold is 0.5). None when the photo had no face left.
    distance: float | None
    created_at: datetime


class NotMeReportsPage(BaseModel):
    items: list[NotMeReportItem]
    total: int
