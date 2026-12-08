"""A photo where no face is found is published to the whole event, so the
detector gets a second look before that is decided.

At its usual 640 px it misses a face that fills the frame, which a small size
finds, and faces that are far, turned or cut off, which a large one finds."""

from __future__ import annotations

import copy
from typing import Any

import cv2  # type: ignore
import numpy as np
from insightface.app.common import Face  # type: ignore[import-untyped]

# Long side of the whole photo in the small look, in pixels.
SMALL = 320
# Long side the photo is brought to for the large look.
LARGE = 1600
# The detector is only ever given a square of the size the usual pass uses: any
# other input costs the photo worker memory it does not have. So the large
# photo is read one square at a time, and the small one sits in a corner.
SQUARE = 640
# Neighbouring squares share at least this much, so a small face on a seam is
# whole in one of them.
SHARED = 160
# The usual pass wants 0.5. Here a doubtful face is worth keeping: the mistake
# the other way publishes someone. Lower than this it is mostly plants and
# screens.
MIN_SCORE = 0.3
# A box lying this much inside a better one is the same face.
SAME_FACE_OVERLAP = 0.5


def second_look(model: Any, image: np.ndarray) -> list[Any]:
    """The faces of an image the usual pass found none on."""
    # The copy shares the loaded network but has its own threshold: the worker
    # analyses several photos at once on one model.
    detector = copy.copy(model.det_model)
    detector.det_thresh = MIN_SCORE
    found = _look_small(detector, image) + _look_by_squares(detector, image)
    faces = _once_each(found)
    for face in faces:
        for task, module in model.models.items():
            if task != "detection":
                module.get(image, face)
    return faces


def _look_small(detector: Any, image: np.ndarray) -> list[Any]:
    small, scale = _resized(image, SMALL)
    square = np.zeros((SQUARE, SQUARE, 3), image.dtype)
    square[: small.shape[0], : small.shape[1]] = small
    return _look(detector, square, scale)


def _look_by_squares(detector: Any, image: np.ndarray) -> list[Any]:
    large, scale = _resized(image, LARGE)
    found: list[Any] = []
    for top in _starts(large.shape[0]):
        for left in _starts(large.shape[1]):
            square = large[top : top + SQUARE, left : left + SQUARE]
            found += _look(detector, square, scale, (left, top))
    return found


def _resized(image: np.ndarray, long_side: int) -> tuple[np.ndarray, float]:
    height, width = image.shape[:2]
    scale = long_side / max(height, width)
    # Shrunk the way the detector shrinks photos itself: other ways lose faces.
    return cv2.resize(image, (round(width * scale), round(height * scale))), scale


def _look(
    detector: Any,
    square: np.ndarray,
    scale: float,
    corner: tuple[int, int] = (0, 0),
) -> list[Any]:
    """The faces on one square, placed in the photo it was taken from."""
    boxes, landmarks = detector.detect(
        square, input_size=(SQUARE, SQUARE), metric="default"
    )
    left, top = corner
    return [
        Face(
            bbox=(box[:4] + (left, top, left, top)) / scale,
            det_score=box[4],
            kps=(points + corner) / scale,
        )
        for box, points in zip(boxes, landmarks)
    ]


def _starts(length: int) -> list[int]:
    """Where the squares start along one side, evenly spread."""
    if length <= SQUARE:
        return [0]
    count = -(-(length - SQUARE) // (SQUARE - SHARED)) + 1
    return [round(i * (length - SQUARE) / (count - 1)) for i in range(count)]


def _once_each(faces: list[Any]) -> list[Any]:
    """The faces, best first, without those found more than once."""
    kept: list[Any] = []
    for face in sorted(faces, key=lambda f: f.det_score, reverse=True):
        if all(_overlap(face.bbox, k.bbox) <= SAME_FACE_OVERLAP for k in kept):
            kept.append(face)
    return kept


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    """How much of the smaller (x1, y1, x2, y2) box the two share. A face cut
    by a seam gives a small box inside the whole one."""
    width = max(0.0, float(min(a[2], b[2]) - max(a[0], b[0])))
    height = max(0.0, float(min(a[3], b[3]) - max(a[1], b[1])))
    smaller = float(min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))
    return width * height / smaller if smaller > 0 else 0.0
