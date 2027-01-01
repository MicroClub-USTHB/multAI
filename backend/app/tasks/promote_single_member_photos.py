"""Gives the group photos analysed before the single-member rule to their
member, when the rule says so (see app/service/single_member_photo.py).

    python -m app.tasks.promote_single_member_photos            # dry run
    python -m app.tasks.promote_single_member_photos --apply

Only photos still waiting for the OK of a single member, with nobody else on
them and no request to remove them, are looked at. Each one the rule accepts
leaves the member's approvals and goes to their photos, as if the photo
worker had decided it today. Decisions already made are never changed. Each
member gets one in-app notification for all their photos. Safe to run again:
a photo given to its member no longer waits for an OK.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.logger import configure_logger, logger
from app.infra.database import engine
from app.service.single_member_photo import face_area, goes_straight_to_member
from db.generated import notifications as notification_queries
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photo_not_me_reports as report_queries
from db.generated import photos as photo_queries


@dataclass(frozen=True)
class PromoteResult:
    looked_at: int
    promoted: int
    # Photos given, per member.
    members: dict[UUID, int]


async def promote(conn: AsyncConnection, *, apply: bool) -> PromoteResult:
    approvals = photo_approval_queries.AsyncQuerier(conn)
    faces = photo_face_queries.AsyncQuerier(conn)
    candidates = [row async for row in approvals.list_single_member_pending_photos()]

    given: list[photo_approval_queries.ListSingleMemberPendingPhotosRow] = []
    for row in candidates:
        areas = {
            box.id: face_area(box.bbox)
            async for box in faces.list_photo_face_boxes(photo_id=row.photo_id)
        }
        if len(areas) < 2:
            continue  # Not a group photo.
        if goes_straight_to_member(
            distance=row.distance,
            member_face_area=areas.get(row.photo_face_id),
            face_areas=areas.values(),
            other_members_on_photo=0,
        ):
            given.append(row)

    members = Counter(row.user_id for row in given)
    logger.info(
        "%d single-member group photos waiting, %d go to their member (%d members)%s",
        len(candidates),
        len(given),
        len(members),
        "" if apply else " [dry run, nothing changed]",
    )
    if apply:
        await _give(conn, given, members)
    return PromoteResult(
        looked_at=len(candidates), promoted=len(given), members=dict(members)
    )


async def _give(
    conn: AsyncConnection,
    given: list[photo_approval_queries.ListSingleMemberPendingPhotosRow],
    members: Counter[UUID],
) -> None:
    faces = photo_face_queries.AsyncQuerier(conn)
    photos = photo_queries.AsyncQuerier(conn)
    reports = report_queries.AsyncQuerier(conn)
    notifications = notification_queries.AsyncQuerier(conn)

    for row in given:
        await photos.lock_photos(photo_ids=[row.photo_id])
        await reports.delete_member_approval_on_photo(
            photo_id=row.photo_id, user_id=row.user_id
        )
        await faces.create_face_match(
            photo_face_id=row.photo_face_id,
            user_id=row.user_id,
            confidence=row.distance,
        )
        await photos.update_photo_status(id=row.photo_id, status="approved")
        await photos.clear_photo_low_confidence(id=row.photo_id)
        await notifications.mark_photo_approval_notifications_read(
            user_id=row.user_id, photo_id=str(row.photo_id)
        )

    for user_id, count in members.items():
        # Nothing may be left to approve: then "you appear in N group
        # photos" has nothing left to ask either.
        await notifications.mark_approval_summary_notifications_read(user_id=user_id)
        noun = "photo" if count == 1 else "photos"
        verb = "is" if count == 1 else "are"
        await notifications.create_notification(
            user_id=user_id,
            type="face_match",
            payload={
                "title": "New photos in your gallery",
                "body": f"{count} {noun} of you {verb} now in your gallery.",
                "count": count,
            },
        )


async def run(apply: bool) -> PromoteResult:
    try:
        # One transaction: all of it or nothing.
        async with engine.begin() as conn:
            return await promote(conn, apply=apply)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true", help="change the data (default: dry run)"
    )
    configure_logger()
    asyncio.run(run(parser.parse_args().apply))
