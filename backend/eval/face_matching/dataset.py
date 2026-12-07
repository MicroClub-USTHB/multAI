"""Dataset loading and the enrollment / probe / gallery split.

Layout: ``<root>/<identity>/<image>.(jpg|jpeg|png|bmp|webp)``. LFW, CelebA
identity splits, CASIA-WebFace and most face datasets unpack to this or can be
symlinked into it.

Optional ``labels.csv`` (``path,identity,x1,y1,x2,y2[,role]``, path relative
to root) says which face in a multi-face photo is the labelled person. Without
a box the face nearest the image centre is used (public datasets are centred
crops); a ``probe`` photo with several faces and no box is an error. ``role`` is ``enroll`` (a selfie, used to build the template, like the
app's enrollment) or ``probe`` (an event photo, searched). When an identity has
roles, they replace the random K-image split for that identity.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


@dataclass(frozen=True)
class LabelledImage:
    path: Path
    rel: str
    identity: str
    bbox: tuple[float, float, float, float] | None = None
    role: str | None = None  # "enroll" | "probe" | None (random split)


@dataclass
class Dataset:
    root: Path
    images: list[LabelledImage]

    def by_identity(self) -> dict[str, list[LabelledImage]]:
        groups: dict[str, list[LabelledImage]] = defaultdict(list)
        for image in self.images:
            groups[image.identity].append(image)
        return {k: sorted(v, key=lambda i: i.rel) for k, v in sorted(groups.items())}


def load_dataset(
    root: Path,
    labels_csv: Path | None = None,
    limit_identities: int | None = None,
) -> Dataset:
    root = root.resolve()
    if not root.is_dir():
        raise SystemExit(f"Dataset root not found: {root}")

    images: list[LabelledImage] = []
    if labels_csv is not None:
        with labels_csv.open(newline="") as fh:
            for row in csv.DictReader(fh):
                bbox = None
                if row.get("x1") not in (None, ""):
                    bbox = (
                        float(row["x1"]),
                        float(row["y1"]),
                        float(row["x2"]),
                        float(row["y2"]),
                    )
                images.append(
                    LabelledImage(
                        path=root / row["path"],
                        rel=row["path"],
                        identity=row["identity"],
                        bbox=bbox,
                        role=(row.get("role") or "").strip().lower() or None,
                    )
                )
    else:
        for ident_dir in sorted(p for p in root.iterdir() if p.is_dir()):
            for img in sorted(ident_dir.rglob("*")):
                if img.suffix.lower() in IMAGE_EXTENSIONS and img.is_file():
                    images.append(
                        LabelledImage(
                            path=img,
                            rel=str(img.relative_to(root)),
                            identity=ident_dir.name,
                        )
                    )

    if limit_identities is not None:
        keep = sorted({i.identity for i in images})[:limit_identities]
        keep_set = set(keep)
        images = [i for i in images if i.identity in keep_set]

    if not images:
        raise SystemExit(f"No images found under {root}")
    return Dataset(root=root, images=images)


@dataclass
class Split:
    """One repetition of the protocol.

    ``gallery``: identity -> its K enrollment images (the enrolled members).
    ``mated``: probes whose owner is in the gallery.
    ``non_mated``: probes whose owner is not enrolled (never-enrollable
    identities, and enrollable identities not sampled into this gallery).
    """

    seed: int
    gallery_size: int
    gallery: dict[str, list[LabelledImage]]
    mated: list[LabelledImage]
    non_mated: list[LabelledImage]


def make_split(
    dataset: Dataset, *, k: int, gallery_size: int | None, seed: int
) -> Split:
    rng = np.random.default_rng(seed)
    groups = dataset.by_identity()

    enroll_imgs: dict[str, list[LabelledImage]] = {}
    probe_imgs: dict[str, list[LabelledImage]] = {}
    never_enrollable: list[LabelledImage] = []
    for identity, imgs in groups.items():
        if any(i.role for i in imgs):
            enroll = [i for i in imgs if i.role == "enroll"]
            probes = [i for i in imgs if i.role != "enroll"]
            if enroll and probes:
                enroll_imgs[identity] = enroll
                probe_imgs[identity] = probes
            else:
                # No selfies: this person can't enroll, so they're a stranger.
                never_enrollable.extend(probes)
            continue
        if len(imgs) < k + 1:
            never_enrollable.extend(imgs)
            continue
        order = rng.permutation(len(imgs))
        shuffled = [imgs[i] for i in order]
        enroll_imgs[identity] = shuffled[:k]
        probe_imgs[identity] = shuffled[k:]

    enrollable = sorted(enroll_imgs)
    n = len(enrollable) if gallery_size is None else min(gallery_size, len(enrollable))
    chosen = set(rng.choice(enrollable, size=n, replace=False).tolist()) if n else set()

    mated: list[LabelledImage] = []
    non_mated: list[LabelledImage] = list(never_enrollable)
    for identity in enrollable:
        if identity in chosen:
            mated.extend(probe_imgs[identity])
        elif any(i.role for i in enroll_imgs[identity]):
            # Not enrolled in this gallery: their event photos are strangers'.
            non_mated.extend(probe_imgs[identity])
        else:
            # Not enrolled in this gallery: every photo of them is a stranger's.
            non_mated.extend(enroll_imgs[identity] + probe_imgs[identity])

    return Split(
        seed=seed,
        gallery_size=n,
        gallery={i: enroll_imgs[i] for i in sorted(chosen)},
        mated=mated,
        non_mated=non_mated,
    )


def enrollable_count(dataset: Dataset, k: int) -> int:
    n = 0
    for imgs in dataset.by_identity().values():
        if any(i.role for i in imgs):
            roles = {i.role for i in imgs}
            n += "enroll" in roles and bool(roles - {"enroll"})
        else:
            n += len(imgs) >= k + 1
    return n
