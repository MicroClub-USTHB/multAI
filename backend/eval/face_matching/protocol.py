"""Glue: one split + one strategy -> a SearchResult plus bookkeeping."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .dataset import LabelledImage, Split
from .extract import ImageFaces
from .metrics import SearchResult, search
from .strategies import enroll

MIN_LABEL_IOU = 0.3


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x1 = np.maximum(a[:, 0], b[0])
    y1 = np.maximum(a[:, 1], b[1])
    x2 = np.minimum(a[:, 2], b[2])
    y2 = np.minimum(a[:, 3], b[3])
    inter = (x2 - x1).clip(min=0) * (y2 - y1).clip(min=0)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / np.maximum(area_a + area_b - inter, 1e-9)


def select_probe_face(image: LabelledImage, faces: ImageFaces) -> int | None:
    """Index of the labelled person's face, or None if it wasn't detected.

    Without a box the face nearest the centre is used, which only suits centred
    crops (LFW). An event photo (``role=probe``) with several faces must carry a
    box: guessing would score the wrong person and corrupt FPIR/misID.
    """
    if faces.error or faces.n_faces == 0:
        return None
    if image.bbox is None and image.role == "probe" and faces.n_faces > 1:
        raise ValueError(
            f"{image.rel}: probe photo has {faces.n_faces} faces but no bbox in "
            "labels.csv; add x1,y1,x2,y2 for the labelled person"
        )
    if image.bbox is not None:
        iou = _iou(faces.bboxes, np.asarray(image.bbox, np.float32))
        best = int(np.argmax(iou))
        return best if iou[best] >= MIN_LABEL_IOU else None
    centres = (faces.bboxes[:, :2] + faces.bboxes[:, 2:]) / 2
    target = np.array([faces.width / 2, faces.height / 2])
    return int(np.argmin(np.linalg.norm(centres - target, axis=1)))


@dataclass
class SplitEval:
    strategy: str
    seed: int
    gallery_size_requested: int | None
    gallery_ids: list[str]  # enrolled identities (after enrollment failures)
    result: SearchResult
    enrollment_attempts: int
    enrollment_failures: int
    mated_detection_misses: int  # mated photos where the person's face wasn't found
    non_mated_detection_misses: int
    probe_decode_errors: int
    failed_enrollees_as_strangers: int  # probes reclassified non-mated after FTE


def evaluate_split(
    split: Split,
    faces: dict[str, ImageFaces],
    strategy: str,
    *,
    gallery_size_requested: int | None,
    impostors_per_probe: int,
) -> SplitEval:
    gallery_ids: list[str] = []
    templates: list[np.ndarray] = []
    failed: set[str] = set()
    for identity, imgs in split.gallery.items():
        tpl = enroll(strategy, [faces[i.rel] for i in imgs])
        if tpl is None:
            # Prod rejects the enrollment, so this person has no embedding and
            # their photos are strangers' photos to the matcher.
            failed.add(identity)
            continue
        gallery_ids.append(identity)
        templates.append(tpl)
    index = {g: n for n, g in enumerate(gallery_ids)}

    vectors: list[np.ndarray] = []
    true_idx: list[int] = []
    n_faces: list[int] = []
    mated_miss = non_mated_miss = decode_err = reclassified = 0

    probes = [(i, True) for i in split.mated] + [(i, False) for i in split.non_mated]
    for image, is_mated in probes:
        f = faces[image.rel]
        if f.error:
            decode_err += 1
        if is_mated and image.identity in failed:
            is_mated = False
            reclassified += 1
        sel = select_probe_face(image, f)
        if sel is None:
            if is_mated:
                mated_miss += 1
            else:
                non_mated_miss += 1
            continue
        vectors.append(f.embeddings[sel])
        true_idx.append(index[image.identity] if is_mated else -1)
        n_faces.append(f.n_faces)

    dim = templates[0].shape[1] if templates else 512
    probe_arr = np.stack(vectors) if vectors else np.zeros((0, dim), np.float32)
    res = search(
        probe_arr,
        np.asarray(true_idx, int),
        templates,
        impostors_per_probe=impostors_per_probe,
        seed=split.seed,
    )
    res.n_faces = np.asarray(n_faces, int)
    return SplitEval(
        strategy=strategy,
        seed=split.seed,
        gallery_size_requested=gallery_size_requested,
        gallery_ids=gallery_ids,
        result=res,
        enrollment_attempts=len(split.gallery),
        enrollment_failures=len(failed),
        mated_detection_misses=mated_miss,
        non_mated_detection_misses=non_mated_miss,
        probe_decode_errors=decode_err,
        failed_enrollees_as_strangers=reclassified,
    )
