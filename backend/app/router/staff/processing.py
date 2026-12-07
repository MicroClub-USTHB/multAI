from fastapi import APIRouter, Depends

from app.container import Container, get_container
from app.deps.cookie_auth import require_multi_team_lead_staff
from app.schema.response.staff.processing import ProcessingProgressResponse
from db.generated.models import StaffUser

router = APIRouter(prefix="/processing")


@router.get("", response_model=ProcessingProgressResponse)
async def get_processing_progress(
    _staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> ProcessingProgressResponse:
    """Admins and multimedia team leads: how far the imported photos are in the
    face analysis, per event, with the current rate."""
    return await container.stats_service.get_processing_progress()
