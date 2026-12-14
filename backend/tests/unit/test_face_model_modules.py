from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import onnxruntime  # type: ignore[import-untyped]
import pytest

from app.core.cpu import available_cpus
from app.service.face_embedding import FaceEmbedding


def test_only_detection_and_recognition_are_loaded_with_session_options(
    tmp_path,
) -> None:
    for name in (
        "1k3d68.onnx",
        "2d106det.onnx",
        "det_10g.onnx",
        "genderage.onnx",
        "w600k_r50.onnx",
    ):
        (tmp_path / name).write_bytes(b"")

    routed: list[tuple[str, onnxruntime.SessionOptions]] = []

    def fake_router(onnx_file: str) -> MagicMock:
        task = "detection" if onnx_file.endswith("det_10g.onnx") else "recognition"
        router = MagicMock()

        def get_model(*, providers, sess_options):  # type: ignore[no-untyped-def]
            routed.append((onnx_file, sess_options))
            return SimpleNamespace(taskname=task)

        router.get_model = get_model
        return router

    fe = FaceEmbedding(providers=["CPUExecutionProvider"])
    with (
        patch("app.service.face_embedding.ensure_available", return_value=str(tmp_path)),
        patch("app.service.face_embedding.model_zoo.ModelRouter", side_effect=fake_router),
    ):
        fe.load_model()

    assert [path.rsplit("/", 1)[-1] for path, _ in routed] == [
        "det_10g.onnx",
        "w600k_r50.onnx",
    ]
    for _, opts in routed:
        assert opts.intra_op_num_threads == available_cpus()
        assert opts.inter_op_num_threads == 1
        assert opts.execution_mode == onnxruntime.ExecutionMode.ORT_SEQUENTIAL
    assert fe.model is not None
    assert set(fe.model.models) == {"detection", "recognition"}


def test_a_missing_recognition_model_is_an_error(tmp_path) -> None:
    (tmp_path / "det_10g.onnx").write_bytes(b"")
    router = MagicMock()
    router.get_model.return_value = SimpleNamespace(taskname="detection")

    fe = FaceEmbedding(providers=["CPUExecutionProvider"])
    with (
        patch("app.service.face_embedding.ensure_available", return_value=str(tmp_path)),
        patch("app.service.face_embedding.model_zoo.ModelRouter", return_value=router),
    ):
        with pytest.raises(RuntimeError, match="recognition"):
            fe.load_model()
