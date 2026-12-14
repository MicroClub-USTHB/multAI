"""Issue #148: the rules of the single-photo enrolment check."""

import cv2  # type: ignore
import numpy as np

from app.service.face_embedding import assess_enrollment_photo


def textured(height: int = 400, width: int = 400, level: int = 140) -> np.ndarray:
    rng = np.random.default_rng(0)
    noise = rng.integers(-60, 60, size=(height, width, 3))
    return np.clip(level + noise, 0, 255).astype(np.uint8)


FACE = (100.0, 100.0, 260.0, 280.0)


def test_good_photo_passes() -> None:
    assert assess_enrollment_photo(textured(), [FACE]).ok


def test_no_face() -> None:
    assert assess_enrollment_photo(textured(), []).reason == "no_face"


def test_several_faces() -> None:
    other = (10.0, 10.0, 90.0, 90.0)
    assert assess_enrollment_photo(textured(), [FACE, other]).reason == "multiple_faces"


def test_face_too_small() -> None:
    tiny = (10.0, 10.0, 30.0, 30.0)
    assert assess_enrollment_photo(textured(), [tiny]).reason == "face_too_small"


def test_too_dark() -> None:
    dark = textured(level=10) // 4
    assert assess_enrollment_photo(dark, [FACE]).reason == "too_dark"


def test_blurry() -> None:
    blurred = cv2.GaussianBlur(np.full((400, 400, 3), 140, np.uint8), (31, 31), 0)
    assert assess_enrollment_photo(blurred, [FACE]).reason == "blurry"
