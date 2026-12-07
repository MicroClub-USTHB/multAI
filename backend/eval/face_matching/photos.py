"""Detection statistics for unlabelled event photos.

Run from ``backend/``::

    python -m eval.face_matching.photos stats --data DIR --out DIR \
        --cache-dir DIR [--det-sizes 640,1280]

Runs production detection (``FaceEmbeddingService.detect_faces`` through the
harness cache) on every photo and reports faces per photo, face sizes in
original and detector pixels, detector confidence, and, when a larger detector
size is given, which faces the production size misses. No labels needed.
Keep ``--out`` outside the repo.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from app.core.config import settings

from .dataset import IMAGE_EXTENSIONS, LabelledImage
from .extract import Extractor, ImageFaces, run

SIZE_BUCKETS = [0, 16, 24, 32, 48, 64, 128, 10**9]


def _images(root: Path) -> list[LabelledImage]:
    root = root.resolve()
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS:
            rel = str(p.relative_to(root))
            out.append(LabelledImage(path=p, rel=rel, identity=rel))
    if not out:
        raise SystemExit(f"no images under {root}")
    return out


def _extract(
    images: list[LabelledImage], cache: Path, det: int, providers: list[str] | None
) -> tuple[Extractor, dict[str, ImageFaces]]:
    ex = Extractor(cache, providers=providers, det_size=(det, det))
    print(f"[extract] det {det}x{det}: {len(images)} photos", flush=True)
    return ex, run(ex.extract_all(images))


def _det_scale(f: ImageFaces, det: int) -> float:
    # insightface resizes the image to fit inside det x det, keeping aspect.
    return min(det / max(f.width, 1), det / max(f.height, 1))


def _bucket(px: float) -> str:
    for lo, hi in zip(SIZE_BUCKETS, SIZE_BUCKETS[1:]):
        if lo <= px < hi:
            return f"{lo}-{hi}" if hi < 10**9 else f">={lo}"
    return "?"


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = (x2 - x1).clip(min=0) * (y2 - y1).clip(min=0)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    bb = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / np.maximum(aa[:, None] + bb[None, :] - inter, 1e-9)


def _pct(x: np.ndarray, q: list[float]) -> list[float]:
    return [float(v) for v in np.percentile(x, q)] if x.size else []


def production_det_size() -> int:
    """The detector size the app runs with (``FACE_EMBEDDING_DET_WIDTH/HEIGHT``)."""
    w, h = settings.FACE_EMBEDDING_DET_WIDTH, settings.FACE_EMBEDDING_DET_HEIGHT
    if w != h:
        raise SystemExit(f"non-square production detector size {w}x{h} not supported")
    return int(w)


def det_sizes(arg: str, prod: int) -> list[int]:
    """Production size first, then the other requested sizes, no duplicates."""
    others = [int(x) for x in arg.split(",") if x.strip()]
    return [prod] + [d for d in dict.fromkeys(others) if d != prod]


def cmd_stats(args: argparse.Namespace) -> int:  # noqa: C901
    images = _images(args.data)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    providers = args.providers.split(",") if args.providers else None
    prod = production_det_size()
    dets = det_sizes(args.det_sizes, prod)
    per_det: dict[int, dict[str, ImageFaces]] = {}
    for det in dets:
        _, per_det[det] = _extract(images, args.cache_dir.resolve(), det, providers)

    summary: dict = {
        "photos": len(images),
        "det_sizes": dets,
        "production_det_size": prod,
        "per_det_size": {},
    }
    for det in dets:
        faces = per_det[det]
        counts = np.array([f.n_faces for f in faces.values()])
        errors = sum(1 for f in faces.values() if f.error)
        widths, det_widths, scores = [], [], []
        for f in faces.values():
            if f.n_faces == 0:
                continue
            w = f.bboxes[:, 2] - f.bboxes[:, 0]
            widths.extend(w.tolist())
            det_widths.extend((w * _det_scale(f, det)).tolist())
            scores.extend(f.det_scores.tolist())
        w_arr, dw_arr, s_arr = np.array(widths), np.array(det_widths), np.array(scores)
        hist = Counter(_bucket(x) for x in dw_arr)
        summary["per_det_size"][str(det)] = {
            "faces_total": int(counts.sum()),
            "decode_errors": errors,
            "photos_with_0_faces": int((counts == 0).sum()),
            "photos_with_1_face": int((counts == 1).sum()),
            "photos_with_2plus_faces": int((counts >= 2).sum()),
            "faces_per_photo_mean": float(counts.mean()),
            "faces_per_photo_max": int(counts.max()),
            "face_width_original_px_p5_25_50_75_95": _pct(w_arr, [5, 25, 50, 75, 95]),
            "face_width_detector_px_p5_25_50_75_95": _pct(dw_arr, [5, 25, 50, 75, 95]),
            "faces_by_detector_px_width": {
                k: hist.get(k, 0) for k in [_bucket(b) for b in SIZE_BUCKETS[:-1]]
            },
            "det_score_p5_25_50": _pct(s_arr, [5, 25, 50]),
        }

    missed_rows = []
    for det in dets[1:]:
        missed = 0
        found_both = 0
        missed_widths = []
        photos_changed_routing = 0  # 1 face at prod size, >=2 at larger
        for rel, big in per_det[det].items():
            small = per_det[prod][rel]
            if small.n_faces == 1 and big.n_faces >= 2:
                photos_changed_routing += 1
            if big.n_faces == 0:
                continue
            if small.n_faces == 0:
                hit = np.zeros(big.n_faces, bool)
            else:
                hit = _iou(big.bboxes, small.bboxes).max(axis=1) >= 0.3
            found_both += int(hit.sum())
            for i in np.where(~hit)[0]:
                missed += 1
                w = float(big.bboxes[i, 2] - big.bboxes[i, 0])
                missed_widths.append(w)
                missed_rows.append(
                    {
                        "photo": rel,
                        "found_at": det,
                        "missed_at": prod,
                        "x1": round(float(big.bboxes[i, 0])),
                        "y1": round(float(big.bboxes[i, 1])),
                        "x2": round(float(big.bboxes[i, 2])),
                        "y2": round(float(big.bboxes[i, 3])),
                        "width_original_px": round(w),
                        "width_at_prod_detector_px": round(
                            w * _det_scale(big, prod), 1
                        ),
                        "det_score": round(float(big.det_scores[i]), 3),
                    }
                )
        total_big = found_both + missed
        summary[f"missed_at_{prod}_vs_{det}"] = {
            "faces_found_at_larger": total_big,
            "also_found_at_production": found_both,
            "missed_at_production": missed,
            "missed_share": missed / total_big if total_big else float("nan"),
            "missed_width_original_px_p5_50_95": _pct(
                np.array(missed_widths), [5, 50, 95]
            ),
            "photos_single_face_at_production_but_multi_at_larger": photos_changed_routing,
        }

    (out / "detection_stats.json").write_text(json.dumps(summary, indent=2))
    if missed_rows:
        with (out / "faces_missed_at_production_size.csv").open("w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(missed_rows[0]))
            wr.writeheader()
            wr.writerows(missed_rows)
    print(json.dumps(summary, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m eval.face_matching.photos",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stats", help="detection statistics")
    s.add_argument("--data", type=Path, required=True, help="folder of event photos")
    s.add_argument(
        "--out", type=Path, required=True, help="output dir (outside the repo)"
    )
    s.add_argument("--cache-dir", type=Path, required=True, help="embedding cache dir")
    s.add_argument("--providers", default=None)
    s.add_argument(
        "--det-sizes",
        default="640,1280",
        help="detector sizes to run; the production size (FACE_EMBEDDING_DET_WIDTH) "
        "is always included and the others are compared against it",
    )
    return cmd_stats(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
