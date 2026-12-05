"""Which devices count as signed in on /user/auth/me."""

import uuid
from datetime import datetime, timedelta, timezone

from app.service.session import live_session_device_ids
from db.generated.models import UserSession

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


def _session(device_id: uuid.UUID, idle: timedelta, absolute: timedelta) -> UserSession:
    return UserSession(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        device_id=device_id,
        created_at=NOW - timedelta(days=1),
        last_active=NOW - timedelta(minutes=5),
        idle_expires_at=NOW + idle,
        absolute_expires_at=NOW + absolute,
    )


def test_live_sessions_mark_their_device_signed_in() -> None:
    live, idle_out, too_old = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    sessions = [
        _session(live, timedelta(days=6), timedelta(days=20)),
        _session(idle_out, timedelta(minutes=-1), timedelta(days=20)),
        _session(too_old, timedelta(days=6), timedelta(seconds=-1)),
    ]
    assert live_session_device_ids(sessions, NOW) == {live}


def test_no_sessions_means_no_signed_in_device() -> None:
    assert live_session_device_ids([], NOW) == set()
