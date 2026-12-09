from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.service.face_embedding import (
    FaceEmbedding,
    FaceEmbeddingService,
    FaceImagePayload,
)


class _Analysis:
    def __init__(self, *, low_confidence_face: bool) -> None:
        self.det_model = SimpleNamespace(det_thresh=0.5)
        self.low_confidence_face = low_confidence_face
        self.thresholds: list[float] = []

    def prepare(self, **_: Any) -> None:
        pass

    def get(self, _: np.ndarray) -> list[SimpleNamespace]:
        threshold = self.det_model.det_thresh
        self.thresholds.append(threshold)
        if threshold >= 0.5 or not self.low_confidence_face:
            return []
        return [
            SimpleNamespace(
                embedding=np.array([0.1, 0.2], dtype=np.float32),
                bbox=(10.0, 20.0, 50.0, 60.0),
                det_score=0.42,
            )
        ]


class _FakeEmbedding(FaceEmbedding):
    def __init__(self, analysis: _Analysis) -> None:
        super().__init__(providers=["CPUExecutionProvider"])
        self.analysis = analysis

    def load_model(self) -> None:
        self.model = self.analysis  # type: ignore[assignment]


def _payload() -> FaceImagePayload:
    return {"filename": "test.jpg", "content_type": "image/jpeg", "bytes": b"data"}


def _service(analysis: _Analysis) -> FaceEmbeddingService:
    service = FaceEmbeddingService(_FakeEmbedding(analysis))
    service._decode_image = lambda _: np.zeros((80, 80, 3), dtype=np.uint8)  # type: ignore[method-assign]
    return service


def test_second_look_retries_at_lower_threshold_and_restores_model_setting() -> None:
    analysis = _Analysis(low_confidence_face=True)
    service = _service(analysis)

    detected = service._detect_faces_sync(_payload())

    assert analysis.thresholds == [0.5, 0.3]
    assert analysis.det_model.det_thresh == 0.5
    assert len(detected) == 1
    assert detected[0].det_score == pytest.approx(0.42)


def test_second_look_returns_empty_when_lower_threshold_finds_nothing() -> None:
    analysis = _Analysis(low_confidence_face=False)
    service = _service(analysis)

    assert service._detect_faces_sync(_payload()) == []
    assert analysis.thresholds == [0.5, 0.3]
    assert analysis.det_model.det_thresh == 0.5


def test_second_look_restores_threshold_when_inference_fails() -> None:
    analysis = _Analysis(low_confidence_face=False)

    def fail_on_second_look(_: np.ndarray) -> list[SimpleNamespace]:
        if analysis.det_model.det_thresh < 0.5:
            raise RuntimeError("inference failed")
        return []

    analysis.get = fail_on_second_look  # type: ignore[method-assign]
    service = _service(analysis)

    with pytest.raises(RuntimeError, match="inference failed"):
        service._detect_faces_sync(_payload())

    assert analysis.det_model.det_thresh == 0.5


def test_second_look_does_not_run_when_first_pass_found_a_face() -> None:
    analysis = _Analysis(low_confidence_face=True)
    analysis.get = lambda _: [  # type: ignore[method-assign]
        SimpleNamespace(
            embedding=np.array([0.1, 0.2], dtype=np.float32),
            bbox=(10.0, 20.0, 50.0, 60.0),
            det_score=0.9,
        )
    ]
    service = _service(analysis)

    detected = service._detect_faces_sync(_payload())

    assert len(detected) == 1
    assert detected[0].det_score == pytest.approx(0.9)
    assert analysis.det_model.det_thresh == 0.5
