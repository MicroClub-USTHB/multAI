from unittest.mock import patch

from app.service.face_embedding import FaceEmbedding


def test_only_detection_and_recognition_are_loaded() -> None:
    with patch("app.service.face_embedding.FaceAnalysis") as face_analysis:
        FaceEmbedding(providers=["CPUExecutionProvider"]).load_model()

    kwargs = face_analysis.call_args.kwargs
    assert kwargs["allowed_modules"] == ["detection", "recognition"]
