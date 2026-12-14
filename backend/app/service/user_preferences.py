"""Member settings (issue #145): auto-approve and which pushes to receive."""

import uuid
from dataclasses import asdict, dataclass, replace

from db.generated import user_preferences as preference_queries


@dataclass(frozen=True)
class Preferences:
    auto_approve_group_photos: bool = False
    notify_all: bool = True
    notify_new_pictures: bool = True
    notify_fully_approved: bool = True
    notify_needs_approval: bool = True

    def as_dict(self) -> dict[str, bool]:
        return asdict(self)


# Which switch decides the push of each notification type. Types not listed
# only follow "All notifications".
PUSH_SWITCH: dict[str, str] = {
    "face_match": "notify_new_pictures",
    "photo_distributed": "notify_new_pictures",
    "photo_approval": "notify_needs_approval",
    "photo_fully_approved": "notify_fully_approved",
    "photo_published_by_team": "notify_fully_approved",
}


def wants_push(prefs: Preferences, notification_type: str) -> bool:
    if not prefs.notify_all:
        return False
    switch = PUSH_SWITCH.get(notification_type)
    return True if switch is None else bool(getattr(prefs, switch))


class UserPreferencesService:
    def __init__(self, querier: preference_queries.AsyncQuerier) -> None:
        self.querier = querier

    async def get(self, user_id: uuid.UUID) -> Preferences:
        row = await self.querier.get_user_preferences(user_id=user_id)
        if row is None:
            return Preferences()
        return Preferences(
            auto_approve_group_photos=row.auto_approve_group_photos,
            notify_all=row.notify_all,
            notify_new_pictures=row.notify_new_pictures,
            notify_fully_approved=row.notify_fully_approved,
            notify_needs_approval=row.notify_needs_approval,
        )

    async def update(self, user_id: uuid.UUID, **changes: bool) -> Preferences:
        merged = replace(await self.get(user_id), **changes)
        await self.querier.upsert_user_preferences(
            preference_queries.UpsertUserPreferencesParams(user_id=user_id, **merged.as_dict())
        )
        return merged
