"""The member routes of "this is not me"."""

import datetime
import uuid
from types import SimpleNamespace
from typing import Literal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.router.mobile.photo_approval import decide_photo_approval
from app.router.mobile.photos import list_my_photos, report_not_me
from app.schema.request.mobile.photo_approval import PhotoApprovalRequest
from app.service.not_me import NotMeResult

pytestmark = pytest.mark.asyncio


def _container() -> MagicMock:
    container = MagicMock()
    container.not_me_service.report = AsyncMock(
        return_value=NotMeResult(kind="group", reassigned=1)
    )
    container.photo_approval_service.decide = AsyncMock(return_value="in_review")
    return container


async def test_not_me_on_a_group_photo_does_not_ask_the_team() -> None:
    """Saying a group photo is not them takes the member off it; it is not a
    request to remove the photo for everyone."""
    user_id, photo_id = uuid.uuid4(), uuid.uuid4()
    container = _container()

    response = await decide_photo_approval(
        photo_id=photo_id,
        req=PhotoApprovalRequest(decision="rejected", reason="not_me"),
        current_user=MagicMock(user_id=user_id),
        container=container,
    )

    container.not_me_service.report.assert_awaited_once_with(
        user_id=user_id, photo_id=photo_id
    )
    container.photo_approval_service.decide.assert_not_awaited()
    assert response["photo_status"] == "not_me"


@pytest.mark.parametrize("reason", [None, "looks", "privacy"])
async def test_other_refusals_still_go_to_the_team(
    reason: Literal["looks", "privacy"] | None,
) -> None:
    container = _container()

    response = await decide_photo_approval(
        photo_id=uuid.uuid4(),
        req=PhotoApprovalRequest(decision="rejected", reason=reason),
        current_user=MagicMock(user_id=uuid.uuid4()),
        container=container,
    )

    container.not_me_service.report.assert_not_awaited()
    assert response["photo_status"] == "in_review"


async def test_the_report_route_says_nothing_about_who_got_the_photo() -> None:
    user_id, photo_id = uuid.uuid4(), uuid.uuid4()
    container = _container()

    response = await report_not_me(
        photo_id=photo_id,
        current_user=MagicMock(user_id=user_id),
        container=container,
    )

    container.not_me_service.report.assert_awaited_once_with(
        user_id=user_id, photo_id=photo_id
    )
    assert response == {"message": "Removed from your photos", "kind": "group"}


async def test_my_photos_say_which_ones_can_be_reported() -> None:
    user_id, matched, public = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    container = MagicMock()
    container.user_photo_service.list_photos = AsyncMock(
        return_value=[
            SimpleNamespace(
                id=photo_id,
                event_id=uuid.uuid4(),
                visibility="private",
                status="approved",
                taken_at=None,
                day_number=None,
                created_at=datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc),
                face_count=1,
            )
            for photo_id in (matched, public)
        ]
    )
    container.face_box_service.for_member = AsyncMock(return_value={})
    container.user_collections_service.favorite_ids = AsyncMock(return_value=set())
    container.not_me_service.linked_photo_ids = AsyncMock(return_value={matched})

    items = await list_my_photos(
        event_id=None,
        sort="desc",
        limit=50,
        offset=0,
        current_user=MagicMock(user_id=user_id),
        container=container,
    )

    assert {item["id"]: item["linked_to_me"] for item in items} == {
        str(matched): True,
        str(public): False,
    }


async def test_only_team_leads_and_admins_list_the_reports() -> None:
    from app.deps.cookie_auth import require_multi_team_lead_staff
    from app.main import app

    (route,) = [
        r
        for r in app.routes
        if getattr(r, "path", "") == "/staff/not-me-reports"
        and "GET" in getattr(r, "methods", set())
    ]
    calls = {d.call for d in route.dependant.dependencies}  # type: ignore[attr-defined]
    assert require_multi_team_lead_staff in calls


async def test_the_reports_page_carries_the_distance() -> None:
    from app.router.staff.not_me_reports import list_not_me_reports

    row = SimpleNamespace(
        photo_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        event_id=uuid.uuid4(),
        event_name="Open Days",
        member_name="Sara",
        kind="own",
        distance=0.47,
        created_at=datetime.datetime(2026, 12, 17, tzinfo=datetime.timezone.utc),
    )
    container = MagicMock()
    container.not_me_service.list_reports = AsyncMock(return_value=(1, [row]))

    page = await list_not_me_reports(
        limit=24, offset=0, _staff=MagicMock(), container=container
    )

    assert page.total == 1
    assert page.items[0].distance == 0.47
    assert page.items[0].member_name == "Sara"
