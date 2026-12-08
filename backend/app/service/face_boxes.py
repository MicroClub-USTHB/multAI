"""Where the faces are on the photos of a page, with one query for the page.

The photo worker stores each box in pixels of the original, next to that
image's size. Clients mostly show smaller copies, so boxes leave here as
fractions of the photo.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from uuid import UUID

from app.schema.response.face_box import FaceBox, MemberFaceBox
from db.generated import photo_faces as photo_face_queries


def normalise_box(raw: str | None) -> FaceBox | None:
    """The stored box as fractions of its image, or None when it cannot be
    placed: no box, or one stored before the image size was recorded."""
    if not raw:
        return None
    try:
        box = json.loads(raw)
        width, height = float(box["image_width"]), float(box["image_height"])
        if width <= 0 or height <= 0:
            return None
        return FaceBox(
            x1=_fraction(box["x1"], width),
            y1=_fraction(box["y1"], height),
            x2=_fraction(box["x2"], width),
            y2=_fraction(box["y2"], height),
        )
    except (ValueError, KeyError, TypeError):
        return None


def _fraction(pixels: float, size: float) -> float:
    # The detector can put a corner slightly outside the image.
    return round(min(max(float(pixels) / size, 0.0), 1.0), 5)


def _own_faces(
    faces: Sequence[photo_face_queries.ListFaceBoxesForMemberRow],
) -> set[int]:
    """Which faces of one photo are the member's, by position: those the worker
    linked to them. A group photo keeps no link, only a request to approve it;
    there it is the face closest to theirs, if close enough to be a match."""
    from app.worker.photo_worker.settings import settings as worker_settings

    linked = {index for index, face in enumerate(faces) if face.is_linked}
    if linked or not faces[0].was_asked:
        return linked
    closest = min(range(len(faces)), key=lambda index: faces[index].distance)
    if faces[closest].distance <= worker_settings.similarity_threshold:
        return {closest}
    return set()


class FaceBoxService:
    def __init__(self, *, photo_face_querier: photo_face_queries.AsyncQuerier) -> None:
        self._faces = photo_face_querier

    async def for_staff(self, photo_ids: Sequence[UUID]) -> dict[UUID, list[FaceBox]]:
        boxes: dict[UUID, list[FaceBox]] = {}
        if not photo_ids:
            return boxes
        async for face in self._faces.list_face_boxes_for_photos(
            photo_ids=list(photo_ids)
        ):
            box = normalise_box(face.bbox)
            if box is not None:
                boxes.setdefault(face.photo_id, []).append(box)
        return boxes

    async def for_member(
        self, *, user_id: UUID, photo_ids: Sequence[UUID]
    ) -> dict[UUID, list[MemberFaceBox]]:
        """Only call this with photos the member may already see."""
        if not photo_ids:
            return {}
        faces: dict[UUID, list[photo_face_queries.ListFaceBoxesForMemberRow]] = {}
        async for face in self._faces.list_face_boxes_for_member(
            user_id=user_id, photo_ids=list(photo_ids)
        ):
            faces.setdefault(face.photo_id, []).append(face)

        boxes: dict[UUID, list[MemberFaceBox]] = {}
        for photo_id, on_photo in faces.items():
            # Chosen among all the faces, before leaving out those without a
            # box, so another face is never taken for theirs in its place.
            mine = _own_faces(on_photo)
            boxes[photo_id] = [
                MemberFaceBox(**box.model_dump(), is_me=index in mine)
                for index, face in enumerate(on_photo)
                if (box := normalise_box(face.bbox)) is not None
            ]
        return boxes
