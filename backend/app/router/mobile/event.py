from typing import List

from fastapi import APIRouter, Depends

from app.container import Container, get_container
from app.deps.token_auth import MobileUserSchema, require_onboarded_mobile_user
from app.schema.request.web.event import JoinEventRequest
from app.schema.response.web.event import JoinEventResponse, UserEventResponse
from app.service.past_photo_match import match_past_photos


router = APIRouter(prefix="/event")


@router.post("/join", response_model=JoinEventResponse)
async def join_event(
    req: JoinEventRequest,
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
) -> JoinEventResponse:
    joined = await container.event_service.join_event_by_code(
        user_id=current_user.user_id, code=req.event_code
    )
    # Members are only recognised in the events they joined: look for them in
    # the photos of this event analysed before they joined.
    await match_past_photos(
        container.conn,
        container.past_photo_match_service,
        current_user.user_id,
        event_id=joined.event_id,
    )
    return joined


@router.get("/me", response_model=List[UserEventResponse])
async def get_my_joined_events(
    container: Container = Depends(get_container),
    current_user: MobileUserSchema = Depends(require_onboarded_mobile_user),
) -> List[UserEventResponse]:
    return await container.event_service.get_my_events(current_user.user_id)
