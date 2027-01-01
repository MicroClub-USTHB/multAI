"""Routes anyone may call: things that are fine to show without signing in."""

import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from app.container import Container, get_container
from app.core.stored_photo_response import ObjectResponse

router = APIRouter(tags=["public"])


@router.get("/events/{event_id}/logo")
async def get_event_logo(
    event_id: uuid.UUID,
    container: Container = Depends(get_container),
) -> Response:
    """An event logo (issue #143). Public so an <img> can load it. The URL
    carries a version that changes with each new logo, so it caches for a year."""
    logo = await container.event_service.open_logo(event_id)
    return ObjectResponse(
        logo,
        media_type=logo.content_type,
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "Content-Disposition": f'inline; filename="{logo.filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
