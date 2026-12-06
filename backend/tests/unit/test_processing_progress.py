import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.deps.cookie_auth import ensure_multi_team_lead_staff
from app.service.stats import StatsService
from db.generated.stats import GetEventProcessingProgressRow


def _row(**overrides: object) -> GetEventProcessingProgressRow:
    values: dict[str, object] = {
        "event_id": uuid.uuid4(),
        "name": "Event",
        "imported": 100,
        "rejected": 0,
        "analysed": 0,
        "running": 0,
        "failed": 0,
        "faces": 0,
        "analysed_last_10_min": 0,
        "last_analysed_at": None,
        "to_import": 0,
    }
    values.update(overrides)
    return GetEventProcessingProgressRow(**values)  # type: ignore[arg-type]


def _service(rows: list[GetEventProcessingProgressRow], awaiting: int = 0):
    querier = MagicMock()

    async def progress():
        for row in rows:
            yield row

    querier.get_event_processing_progress = MagicMock(side_effect=progress)
    querier.count_import_requests_awaiting_review = AsyncMock(return_value=awaiting)
    return StatsService(querier)


async def test_waiting_photos_and_finish_time_follow_the_current_rate() -> None:
    service = _service(
        [
            _row(
                name="Brandiha",
                imported=6303,
                rejected=27,
                analysed=636,
                failed=4,
                faces=1325,
                analysed_last_10_min=150,
            ),
            _row(name="IceBreak", imported=1460),
        ],
        awaiting=4,
    )

    result = await service.get_processing_progress()

    brandiha, icebreak = result.events
    assert brandiha.to_analyse == 6276
    assert brandiha.waiting == 6276 - 636 - 4
    assert brandiha.is_analysing
    assert icebreak.waiting == 1460 and not icebreak.is_analysing
    assert result.totals.waiting == brandiha.waiting + 1460
    assert result.rate_per_minute == 15
    assert result.remaining_minutes == pytest.approx(result.totals.waiting / 15)
    assert result.import_requests_awaiting_review == 4


async def test_no_finish_time_when_photos_wait_but_nothing_moves() -> None:
    result = await _service([_row(imported=10)]).get_processing_progress()

    assert result.totals.waiting == 10
    assert result.remaining_minutes is None


async def test_everything_analysed_is_done() -> None:
    result = await _service([_row(imported=10, analysed=10)]).get_processing_progress()

    assert result.totals.waiting == 0
    assert result.remaining_minutes == 0
    assert not result.events[0].is_analysing


@pytest.mark.parametrize("role", ["admin", "multi_team_lead"])
def test_admins_and_team_leads_see_the_progress(role: str) -> None:
    staff = SimpleNamespace(role=role)
    assert ensure_multi_team_lead_staff(staff) is staff  # type: ignore[arg-type]


def test_other_staff_do_not() -> None:
    with pytest.raises(HTTPException) as exc:
        ensure_multi_team_lead_staff(SimpleNamespace(role="multi"))  # type: ignore[arg-type]
    assert exc.value.status_code == 403
