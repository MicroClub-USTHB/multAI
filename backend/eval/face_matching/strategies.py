"""Enrollment strategies: K enrollment images -> the member's stored template.

``current`` mirrors ``FaceEmbeddingService.compute_average_embedding_stream``
exactly (``faces[0]`` per image, float32 mean of raw embeddings, refuse if any
image has no face). The others change one thing at a time (issue #111, step 3).
A template is an ``(m, d)`` array: m=1 for a single stored vector, m=K for
``multi_vector`` (score = closest of the K vectors).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .extract import ImageFaces

Template = np.ndarray


def _normed(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True).clip(min=1e-12)


def _first(f: ImageFaces) -> np.ndarray:
    return f.embeddings[0]


def _largest(f: ImageFaces) -> np.ndarray:
    b = f.bboxes
    area = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return f.embeddings[int(np.argmax(area))]


def _most_confident(f: ImageFaces) -> np.ndarray:
    return f.embeddings[int(np.argmax(f.det_scores))]


def _mean_raw(vs: list[np.ndarray]) -> Template:
    return np.mean(np.stack(vs).astype(np.float32), axis=0, keepdims=True)


def _mean_normed(vs: list[np.ndarray]) -> Template:
    return np.mean(_normed(np.stack(vs).astype(np.float32)), axis=0, keepdims=True)


def _all(vs: list[np.ndarray]) -> Template:
    return np.stack(vs).astype(np.float32)


Picker = Callable[[ImageFaces], np.ndarray]
Combiner = Callable[[list[np.ndarray]], Template]

STRATEGIES: dict[str, tuple[Picker, Combiner, str]] = {
    "current": (_first, _mean_raw, "faces[0], mean of raw embeddings (production)"),
    "largest_face": (_largest, _mean_raw, "largest face, mean of raw embeddings"),
    "most_confident": (
        _most_confident,
        _mean_raw,
        "highest det_score face, mean of raw embeddings",
    ),
    "normed_mean": (_first, _mean_normed, "faces[0], mean of L2-normalized embeddings"),
    "multi_vector": (_first, _all, "faces[0], keep all K vectors, closest one scores"),
    "largest_normed_mean": (
        _largest,
        _mean_normed,
        "largest face, mean of L2-normalized embeddings",
    ),
    "largest_multi_vector": (
        _largest,
        _all,
        "largest face, keep all K vectors, closest one scores",
    ),
}


def enroll(strategy: str, images: list[ImageFaces]) -> Template | None:
    """Return the template, or None when enrollment is refused.

    Production refuses enrollment (HTTP 400) when any image has no face or
    cannot be decoded; every strategy applies the same rule. It takes no second
    look, so a face only that finds counts as no face here.
    """
    pick, combine, _ = STRATEGIES[strategy]
    if not images or any(f.error or f.n_faces == 0 or f.second_look for f in images):
        return None
    return combine([pick(f) for f in images])


def describe(strategy: str) -> str:
    return STRATEGIES[strategy][2]
