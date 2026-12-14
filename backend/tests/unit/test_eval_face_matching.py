"""Model-free tests for the face-matching evaluation harness (backend/eval)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from app.service.face_embedding import FaceEmbedding
from eval.face_matching import metrics as M
from eval.face_matching.dataset import load_dataset, make_split
from eval.face_matching.extract import Extractor, ImageFaces, parity_check
from eval.face_matching.protocol import evaluate_split, select_probe_face
from eval.face_matching.strategies import enroll


def unit(*xs: float) -> np.ndarray:
    v = np.array(xs, float)
    return v / np.linalg.norm(v)


# -- metrics ---------------------------------------------------------------


def test_search_matches_pgvector_cosine_distance() -> None:
    rng = np.random.default_rng(1)
    gallery = [rng.normal(size=(1, 8)) * 3 for _ in range(4)]  # unnormalized, like prod
    probe = rng.normal(size=(1, 8))
    res = M.search(probe, np.array([-1]), gallery, impostors_per_probe=0)
    expected = [
        1 - float(probe[0] @ g[0]) / (np.linalg.norm(probe) * np.linalg.norm(g[0]))
        for g in gallery
    ]
    assert res.top1_idx[0] == int(np.argmin(expected))
    assert res.top1_dist[0] == pytest.approx(min(expected))
    assert res.top2_dist[0] == pytest.approx(sorted(expected)[1])


def test_multi_vector_template_scores_closest_vector() -> None:
    gallery = [np.stack([unit(1, 0, 0), unit(0, 1, 0)]), unit(0, 0, 1)[None]]
    res = M.search(unit(0, 1, 0)[None], np.array([0]), gallery, impostors_per_probe=0)
    assert res.top1_idx[0] == 0
    assert res.top1_dist[0] == pytest.approx(0.0)
    assert res.true_rank[0] == 1


def _toy() -> M.SearchResult:
    gallery = [unit(1, 0, 0)[None], unit(0, 1, 0)[None], unit(0, 0, 1)[None]]
    probes = np.stack(
        [
            unit(1, 0.1, 0),  # mated id0, correct, close
            unit(0.1, 1, 0),  # mated id1, correct, close
            unit(1, 0.2, 0),  # mated id2 but closest is id0 -> misID
            unit(0, 0.3, 1),  # mated id2, correct
            unit(1, 1, 1),  # stranger, ~0.42 from everyone
            unit(1, 0.05, 0),  # stranger, very close to id0 -> false positive
        ]
    )
    return M.search(
        probes, np.array([0, 1, 2, 2, -1, -1]), gallery, impostors_per_probe=0
    )


def test_rates_count_fpir_fnir_and_misid() -> None:
    res = _toy()
    r = M.rates(res, np.array([0.1, 0.5]), mated_shares=(0.5,))
    assert r["n_mated"] == 4 and r["n_non_mated"] == 2
    # t=0.1: one stranger matched; 3 correct, 1 wrong member
    assert np.asarray(r["fpir"])[0] == pytest.approx(0.5)
    assert np.asarray(r["misid_rate"])[0] == pytest.approx(0.25)
    assert np.asarray(r["fnir"])[0] == pytest.approx(0.25)
    # t=0.5: both strangers matched
    assert np.asarray(r["fpir"])[1] == pytest.approx(1.0)
    # FDR on the mix at t=0.1: (1 fp + 1 misid) / (1 + 1 + 3)
    assert np.asarray(r["fdr_dataset_mix"])[0] == pytest.approx(2 / 5)
    # FDR at share 0.5: (0.5*0.5 + 0.5*0.25) / (that + 0.5*0.75)
    wrong = 0.5 * 0.5 + 0.5 * 0.25
    assert np.asarray(r["fdr_at_mated_share_0.5"])[0] == pytest.approx(
        wrong / (wrong + 0.5 * 0.75)
    )


def test_fnir_end_to_end_counts_detection_misses() -> None:
    r = M.rates(_toy(), np.array([0.1]), mated_detection_misses=4)
    assert np.asarray(r["fnir_end_to_end"])[0] == pytest.approx(1 - 3 / 8)


def test_threshold_for_fpir_is_exact() -> None:
    d = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    out = M.threshold_for_fpir(d, 0.2)
    assert out["fpir"] == pytest.approx(0.2)
    assert 0.2 <= out["threshold"] < 0.3
    assert not out["resolution_limited"]
    assert M.threshold_for_fpir(d, 0.001)["resolution_limited"]
    assert M.threshold_for_fpir(d, 0.001)["fpir"] == 0.0


def test_cmc_and_wilson() -> None:
    # the misidentified probe's owner is 3rd closest
    c = M.cmc(_toy(), ranks=(1, 2, 3))
    assert c["rank_1"] == pytest.approx(0.75)
    assert c["rank_2"] == pytest.approx(0.75)
    assert c["rank_3"] == pytest.approx(1.0)
    lo, hi = M.wilson(5, 100)
    assert lo == pytest.approx(0.0215, abs=1e-3) and hi == pytest.approx(
        0.1118, abs=1e-3
    )


# -- strategies / protocol --------------------------------------------------


def _faces(
    embs: list[list[float]], boxes: list[list[float]], scores: list[float]
) -> ImageFaces:
    return ImageFaces(
        embeddings=np.array(embs, np.float32),
        bboxes=np.array(boxes, np.float32),
        det_scores=np.array(scores, np.float32),
        width=100,
        height=100,
    )


def test_current_strategy_mirrors_production_and_variants_differ() -> None:
    a = _faces([[3, 0], [0, 1]], [[0, 0, 10, 10], [0, 0, 50, 50]], [0.9, 0.6])
    b = _faces([[1, 1], [0, 2]], [[0, 0, 10, 10], [0, 0, 60, 60]], [0.5, 0.8])
    np.testing.assert_allclose(enroll("current", [a, b]), [[2.0, 0.5]])
    np.testing.assert_allclose(enroll("largest_face", [a, b]), [[0.0, 1.5]])
    np.testing.assert_allclose(enroll("most_confident", [a, b]), [[1.5, 1.0]])
    np.testing.assert_allclose(
        enroll("normed_mean", [a, b]), [[(1 + 2**-0.5) / 2, 2**-0.5 / 2]], rtol=1e-6
    )
    assert enroll("multi_vector", [a, b]).shape == (2, 2)
    empty = ImageFaces(
        np.zeros((0, 2), np.float32),
        np.zeros((0, 4), np.float32),
        np.zeros(0, np.float32),
        1,
        1,
    )
    assert enroll("current", [a, empty]) is None


def test_probe_face_selection_uses_label_then_centre() -> None:
    from eval.face_matching.dataset import LabelledImage

    f = _faces([[1, 0], [0, 1]], [[0, 0, 20, 20], [40, 40, 60, 60]], [0.9, 0.9])
    img = LabelledImage(Path("x"), "x", "id")
    assert select_probe_face(img, f) == 1  # nearest the centre (50, 50)
    labelled = LabelledImage(Path("x"), "x", "id", bbox=(1, 1, 19, 19))
    assert select_probe_face(labelled, f) == 0
    missing = LabelledImage(Path("x"), "x", "id", bbox=(80, 80, 99, 99))
    assert select_probe_face(missing, f) is None


def test_event_probe_with_several_faces_needs_a_bbox() -> None:
    from eval.face_matching.dataset import LabelledImage

    two = _faces([[1, 0], [0, 1]], [[0, 0, 20, 20], [40, 40, 60, 60]], [0.9, 0.9])
    probe = LabelledImage(Path("x"), "x", "id", role="probe")
    with pytest.raises(ValueError, match="no bbox"):
        select_probe_face(probe, two)
    one = _faces([[1, 0]], [[40, 40, 60, 60]], [0.9])
    assert select_probe_face(probe, one) == 0  # a single face is unambiguous


def test_photo_stats_use_the_configured_production_size() -> None:
    from app.core.config import settings
    from eval.face_matching.photos import det_sizes, production_det_size

    assert production_det_size() == settings.FACE_EMBEDDING_DET_WIDTH
    assert det_sizes("1280,640", 640) == [640, 1280]
    assert det_sizes("1280", 640) == [640, 1280]
    assert det_sizes("640,640,1280", 640) == [640, 1280]


# -- dataset + extraction with a fake model ---------------------------------


def _detector(*close_ups: list[float]) -> SimpleNamespace:
    """The detector the second look uses; finds these boxes in the small look,
    where the photo sits in the corner of an otherwise black square."""

    def detect(
        image: np.ndarray, input_size: tuple[int, int], metric: str
    ) -> tuple[np.ndarray, np.ndarray]:
        found = [] if image[-1, -1].any() else list(close_ups)
        return np.array(found).reshape(-1, 5), np.zeros((len(found), 5, 2))

    return SimpleNamespace(det_thresh=0.5, detect=detect)


class _FakeAnalysis:
    """Stands in for insightface: one face whose embedding depends on colour."""

    det_model = _detector()
    models: dict[str, object] = {}

    def prepare(self, **_: object) -> None:
        pass

    def get(self, img: np.ndarray) -> list[SimpleNamespace]:
        colour = img.reshape(-1, 3).mean(axis=0)  # BGR, as production passes it
        if colour.sum() < 1:  # black image = no face
            return []
        # identity from the red channel, per-photo noise from the green one
        base = np.random.default_rng(int(colour[2])).normal(size=16)
        noise = np.random.default_rng(1000 + int(colour[1])).normal(size=16)
        emb = (base + 0.2 * noise).astype(np.float32)
        h, w = img.shape[:2]
        return [
            SimpleNamespace(
                bbox=np.array([w * 0.25, h * 0.25, w * 0.75, h * 0.75]),
                det_score=0.9,
                embedding=emb,
            )
        ]


class _FakeFaceEmbedding(FaceEmbedding):
    def load_model(self) -> None:
        self.model = _FakeAnalysis()


def _make_dataset(root: Path, n_ids: int = 6, per_id: int = 5) -> None:
    for i in range(n_ids):
        d = root / f"person_{i}"
        d.mkdir(parents=True)
        for j in range(per_id):
            # same identity -> same red channel; tiny per-image change in green
            img = np.full((32, 32, 3), (0, j, 20 + 10 * i), np.uint8)  # BGR
            cv2.imwrite(str(d / f"{j}.png"), img)
    lonely = root / "stranger"
    lonely.mkdir()
    cv2.imwrite(str(lonely / "0.png"), np.full((32, 32, 3), (0, 0, 200), np.uint8))
    cv2.imwrite(str(lonely / "1.png"), np.zeros((32, 32, 3), np.uint8))  # no face


def test_split_keeps_gallery_and_strangers_apart(tmp_path: Path) -> None:
    _make_dataset(tmp_path)
    ds = load_dataset(tmp_path)
    split = make_split(ds, k=3, gallery_size=4, seed=0)
    assert len(split.gallery) == 4
    assert all(len(v) == 3 for v in split.gallery.values())
    assert {i.identity for i in split.mated} <= set(split.gallery)
    assert not ({i.identity for i in split.non_mated} & set(split.gallery))
    enroll_rels = {i.rel for v in split.gallery.values() for i in v}
    assert not enroll_rels & {i.rel for i in split.mated}


def test_extractor_runs_production_service_and_caches(tmp_path: Path) -> None:
    data, cache = tmp_path / "data", tmp_path / "cache"
    _make_dataset(data)
    ds = load_dataset(data)
    ex = Extractor(
        cache,
        providers=["CPUExecutionProvider"],
        face_embedding_factory=_FakeFaceEmbedding,
    )
    faces = asyncio.run(ex.extract_all(ds.images))
    assert ex.model_calls == len(ds.images)
    assert faces["stranger/1.png"].n_faces == 0

    split = make_split(ds, k=3, gallery_size=None, seed=0)
    parity = asyncio.run(parity_check(ex, split.gallery, faces, n_samples=10, seed=0))
    assert parity.failures == [] and parity.identities_checked == 6
    assert parity.max_abs_diff < 1e-6

    se = evaluate_split(
        split, faces, "current", gallery_size_requested=None, impostors_per_probe=5
    )
    assert se.non_mated_detection_misses == 1
    assert len(se.gallery_ids) == 6
    assert (
        se.result.top1_idx[se.result.mated] == se.result.true_idx[se.result.mated]
    ).mean() > 0.5

    again = Extractor(
        cache,
        providers=["CPUExecutionProvider"],
        face_embedding_factory=_FakeFaceEmbedding,
    )
    asyncio.run(again.extract_all(ds.images))
    assert again.model_calls == 0


class _CloseUpAnalysis(_FakeAnalysis):
    """Every face fills the frame: only the second look finds it."""

    det_model = _detector([1.0, 1.0, 30.0, 30.0, 0.9])
    models = {
        "recognition": SimpleNamespace(
            get=lambda image, face: setattr(face, "embedding", np.ones(16, np.float32))
        )
    }

    def get(self, img: np.ndarray) -> list[SimpleNamespace]:
        return []


class _CloseUpFaceEmbedding(FaceEmbedding):
    def load_model(self) -> None:
        self.model = _CloseUpAnalysis()


def test_a_second_look_face_counts_for_photos_but_not_enrollment(
    tmp_path: Path,
) -> None:
    _make_dataset(tmp_path / "data", n_ids=1, per_id=1)
    ds = load_dataset(tmp_path / "data")
    ex = Extractor(
        tmp_path / "cache",
        providers=["CPUExecutionProvider"],
        face_embedding_factory=_CloseUpFaceEmbedding,
    )

    found = asyncio.run(ex.extract_all(ds.images))["person_0/0.png"]

    assert found.n_faces == 1 and found.second_look
    # Enrollment takes no second look, so production refuses this selfie.
    assert enroll("current", [found]) is None


def test_roles_replace_the_random_split(tmp_path: Path) -> None:
    for d in ("selfies/ana", "selfies/bo", "event"):
        (tmp_path / d).mkdir(parents=True)
    rows = ["path,identity,x1,y1,x2,y2,role"]
    for person in ("ana", "bo"):
        for j in range(3):
            rows.append(f"selfies/{person}/{j}.jpg,{person},,,,,enroll")
    for j in range(4):
        rows.append(f"event/{j}.jpg,ana,0,0,10,10,probe")
    rows.append("event/9.jpg,stranger_1,0,0,10,10,probe")
    rows.append("event/8.jpg,carl,0,0,10,10,probe")  # no selfies -> stranger
    labels = tmp_path / "labels.csv"
    labels.write_text("\n".join(rows) + "\n")
    ds = load_dataset(tmp_path, labels)
    from eval.face_matching.dataset import enrollable_count

    assert enrollable_count(ds, k=3) == 1  # bo has selfies but no probes
    split = make_split(ds, k=3, gallery_size=None, seed=0)
    assert set(split.gallery) == {"ana"}
    assert all(i.role == "enroll" for i in split.gallery["ana"])
    assert {i.rel for i in split.mated} == {f"event/{j}.jpg" for j in range(4)}
    assert {i.identity for i in split.non_mated} == {"stranger_1", "carl"}
