from fastapi import APIRouter, Depends, Query

from app.container import Container, get_container
from app.deps.cookie_auth import require_multi_team_lead_staff
from app.schema.response.staff.not_me_reports import NotMeReportItem, NotMeReportsPage
from db.generated.models import StaffUser

router = APIRouter(prefix="/not-me-reports")


@router.get("", response_model=NotMeReportsPage)
async def list_not_me_reports(
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _staff: StaffUser = Depends(require_multi_team_lead_staff),
    container: Container = Depends(get_container),
) -> NotMeReportsPage:
    """Photos members said are not them, newest first: the matching mistakes
    members caught, with how close each match was."""
    total, items = await container.not_me_service.list_reports(
        limit=limit, offset=offset
    )
    return NotMeReportsPage(
        items=[NotMeReportItem.model_validate(item) for item in items], total=total
    )
