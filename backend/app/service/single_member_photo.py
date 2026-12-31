"""When a group photo goes straight to the one member recognised on it.

A photo with several faces asks every member recognised on it to approve it.
Most of the time only one member is recognised: the others are strangers,
people far behind, faces on a poster or a screen. Asking that member to
approve "their own" photo is friction (they say yes 99% of the time), so the
photo goes to them like a photo of them alone when:

- no other member is on the photo (matched or asked);
- their face is the main one: at least a share of the area of the largest
  face, so a photo where they are only in the background still asks them;
- the match is clear: a distance well under the matching threshold, so a
  doubtful match is still checked by the member.

Anything uncertain (no face box, two members, a weak match) falls back to the
approval, which is how every group photo was handled before.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any


def face_area(bbox: Any) -> float | None:
    """Area in pixels of a stored face box (JSON text or dict with x1, y1,
    x2, y2), or None when the box is missing or unreadable."""
    if bbox is None:
        return None
    if isinstance(bbox, str):
        try:
            bbox = json.loads(bbox)
        except ValueError:
            return None
    if not isinstance(bbox, Mapping):
        return None
    try:
        width = float(bbox["x2"]) - float(bbox["x1"])
        height = float(bbox["y2"]) - float(bbox["y1"])
    except (KeyError, TypeError, ValueError):
        return None
    if width <= 0 or height <= 0:
        return None
    return width * height


def goes_straight_to_member(
    *,
    distance: float,
    member_face_area: float | None,
    face_areas: Iterable[float | None],
    other_members_on_photo: int,
) -> bool:
    """True if the photo goes to the member's photos without asking them.

    face_areas: every face of the photo, the member's included."""
    from app.worker.photo_worker.settings import settings as worker_settings

    if other_members_on_photo > 0:
        return False
    if distance >= worker_settings.single_member_max_distance:
        return False
    if member_face_area is None:
        return False
    largest = max((a for a in face_areas if a is not None), default=None)
    if largest is None:
        return False
    return member_face_area >= worker_settings.single_member_min_face_share * largest
