import re
import uuid
from fastapi import APIRouter, Depends, Form, UploadFile
from typing import List, Optional

from app.core.exceptions import AppException
from app.core.image_validation import build_image_payload
from app.schema.request.web.event import UpdateEventDetailsRequest

from app.container import get_container, Container

from app.deps.cookie_auth import get_current_staff_user
from app.schema.response.web.event import (
    EventResponse,
)

from db.generated import models

router = APIRouter(prefix="/events")


@router.get("/", response_model=List[EventResponse])
async def list_events(
    limit: int = 10,
    offset: int = 0,
    name: Optional[str] = None,
    status: Optional[models.EventStatus] = None,
    container: Container = Depends(get_container),
    current_staff: models.StaffUser = Depends(get_current_staff_user),
) -> List[EventResponse]:
    """Staff Only: List all events with optional filters."""

    if name:
        return await container.event_service.find_events_by_name(name)

    return await container.event_service.list_events(
        limit=limit, offset=offset, status=status
    )


@router.post("/{event_id}/archive", response_model=EventResponse)
async def archive_event(
    event_id: uuid.UUID,
    container: Container = Depends(get_container),
    current_staff: models.StaffUser = Depends(get_current_staff_user),  # Use Staff Dep
) -> EventResponse:
    """Staff Only: Archive an event."""
    return await container.event_service.update_status(event_id, "archived")


@router.post("/{event_id}/schedule", response_model=EventResponse)
async def schedule_event(
    event_id: uuid.UUID,
    container: Container = Depends(get_container),
    current_staff: models.StaffUser = Depends(get_current_staff_user),  # Use Staff Dep
) -> EventResponse:
    """Staff Only: Move to scheduled."""
    return await container.event_service.update_status(event_id, "scheduled")


@router.post("/{event_id}/draft", response_model=EventResponse)
async def draft_event(
    event_id: uuid.UUID,
    container: Container = Depends(get_container),
    current_staff: models.StaffUser = Depends(get_current_staff_user),
) -> EventResponse:
    """Staff Only: Move an event back to draft status."""
    return await container.event_service.update_status(event_id, "draft")


_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
LOGO_MAX_BYTES = 2 * 1024 * 1024


@router.post("/{event_id}/logo", response_model=EventResponse)
async def upload_event_logo(
    event_id: uuid.UUID,
    file: UploadFile,
    color: str = Form(..., description="Main colour of the logo, #RRGGBB"),
    container: Container = Depends(get_container),
    current_staff: models.StaffUser = Depends(get_current_staff_user),
) -> EventResponse:
    """Staff: set the event logo and its main colour (issue #143). PNG, JPEG or
    WebP up to 2 MB; the colour is picked in the dashboard from the logo."""
    if not _HEX_COLOR.match(color):
        raise AppException.bad_request("color must look like #RRGGBB")
    payload = await build_image_payload(file, max_size=LOGO_MAX_BYTES)
    return await container.event_service.set_logo(
        event_id,
        data=payload.bytes,
        content_type=payload.content_type,
        filename=payload.filename,
        color=color,
    )


@router.patch("/{event_id}", response_model=EventResponse)
async def update_event_details(
    event_id: uuid.UUID,
    req: UpdateEventDetailsRequest,
    container: Container = Depends(get_container),
    current_staff: models.StaffUser = Depends(get_current_staff_user),
) -> EventResponse:
    """Staff: description, internal/external type and cover photo (issue #143)."""
    return await container.event_service.update_details(
        event_id,
        description=req.description,
        event_type=req.event_type,
        cover_photo_id=req.cover_photo_id,
    )
