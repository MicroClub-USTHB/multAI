"""Run every image through the production detection/embedding code, once.

Probes go through ``FaceEmbeddingService.detect_faces`` (what the photo worker
calls). The service's model is wrapped in a recorder so the raw insightface
faces (bbox, det_score, embedding, in the order the model returns them) are
kept too: the enrollment variants need them. Results are cached per image
(sha256 of the bytes + model name + detector size + the source of
``app.service.face_embedding``), so threshold sweeps and re-runs never touch
the model again, and a change to production preprocessing invalidates it.

``parity_check`` then calls the real ``compute_average_embedding`` on a sample
of identities and asserts the cached ``current`` strategy reproduces it, so
the numbers describe the code that runs in production.
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from fastapi import HTTPException  # what AppException.bad_request() raises
from app.service import face_embedding as face_embedding_module
from app.service import face_second_look as face_second_look_module
from app.service.face_embedding import (
    FaceEmbedding,
    FaceEmbeddingService,
    FaceImagePayload,
)

from .dataset import LabelledImage

CACHE_VERSION = 1


def _code_fingerprint() -> str:
    """Hash of the production modules that turn image bytes into faces.

    Part of the cache key, so a change to decoding, preprocessing or model
    setup in ``app.service.face_embedding`` (for example the BGR/RGB input
    order) can't silently reuse stale embeddings.
    """
    src = inspect.getsource(face_embedding_module)
    src += inspect.getsource(face_second_look_module)
    return hashlib.sha256(src.encode()).hexdigest()[:12]


@dataclass(frozen=True)
class ImageFaces:
    """Faces found in one image, in model order. ``error`` set if undecodable."""

    embeddings: np.ndarray  # (n, d) float32, raw (not normalized) like prod
    bboxes: np.ndarray  # (n, 4) float32
    det_scores: np.ndarray  # (n,) float32
    width: int
    height: int
    error: str | None = None
    # Found only by the second look event photos get; enrollment has none.
    second_look: bool = False

    @property
    def n_faces(self) -> int:
        return int(self.embeddings.shape[0])


class _RecordingModel:
    """Proxy around insightface FaceAnalysis that remembers the last result."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.last_faces: list[Any] = []
        self.last_shape: tuple[int, ...] = ()
        self.second_look = False

    def record_second_look(self, faces: list[Any]) -> None:
        self.last_faces = list(faces)
        self.second_look = bool(faces)

    def get(self, img: np.ndarray, *args: Any, **kwargs: Any) -> Any:
        faces = self._inner.get(img, *args, **kwargs)
        self.last_faces = list(faces)
        self.last_shape = tuple(img.shape)
        return faces

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def _content_type(path: Path) -> str:
    return {
        ".png": "image/png",
        ".bmp": "image/bmp",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "image/jpeg")


def payload_for(image: LabelledImage) -> FaceImagePayload:
    return FaceImagePayload(
        filename=image.rel,
        content_type=_content_type(image.path),
        bytes=image.path.read_bytes(),
    )


class Extractor:
    def __init__(
        self,
        cache_dir: Path,
        providers: list[str] | None = None,
        det_size: tuple[int, int] | None = None,
        face_embedding_factory: Any = FaceEmbedding,
    ) -> None:
        self._cache_dir = cache_dir
        self._providers = providers
        self._det_size = det_size
        self._factory = face_embedding_factory  # tests inject a fake model here
        self._service: FaceEmbeddingService | None = None
        self._recorder: _RecordingModel | None = None
        # Config is read from the same FaceEmbedding defaults prod uses.
        probe = face_embedding_factory(providers=providers, det_size=det_size)
        self.model_name = probe.model_name
        self.det_size_used = tuple(probe.det_size)
        self.providers_used = list(probe.providers)
        self._key_suffix = (
            f"v{CACHE_VERSION}|{self.model_name}|"
            f"{self.det_size_used[0]}x{self.det_size_used[1]}|"
            f"{_code_fingerprint()}"
        )
        self._mem: dict[str, ImageFaces] = {}
        self.model_calls = 0
        self.images_seen = 0

    # -- model -------------------------------------------------------------
    def service(self) -> FaceEmbeddingService:
        if self._service is None:
            fe = self._factory(providers=self._providers, det_size=self._det_size)
            self._service = FaceEmbeddingService(face_embedding=fe)
            self._service.prepare()
            recorder = self._recorder = _RecordingModel(fe.model)
            fe.model = recorder
            look = self._service.second_look

            def recorded_look(model: Any, image: np.ndarray) -> list[Any]:
                faces = look(model, image)
                recorder.record_second_look(faces)
                return faces

            self._service.second_look = recorded_look  # type: ignore[method-assign]
        return self._service

    # -- cache -------------------------------------------------------------
    def _cache_path(self, data: bytes) -> Path:
        digest = hashlib.sha256(data + self._key_suffix.encode()).hexdigest()
        return self._cache_dir / digest[:2] / f"{digest}.npz"

    def _load(self, path: Path) -> ImageFaces | None:
        if not path.exists():
            return None
        with np.load(path, allow_pickle=False) as z:
            err = str(z["error"]) if "error" in z.files else ""
            return ImageFaces(
                embeddings=z["embeddings"],
                bboxes=z["bboxes"],
                det_scores=z["det_scores"],
                width=int(z["width"]),
                height=int(z["height"]),
                error=err or None,
                second_look="second_look" in z.files and bool(z["second_look"]),
            )

    def _store(self, path: Path, faces: ImageFaces) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp.npz")
        np.savez_compressed(
            tmp,
            embeddings=faces.embeddings,
            bboxes=faces.bboxes,
            det_scores=faces.det_scores,
            width=faces.width,
            height=faces.height,
            error=faces.error or "",
            second_look=faces.second_look,
        )
        tmp.replace(path)

    # -- extraction --------------------------------------------------------
    async def _extract_one(self, image: LabelledImage) -> ImageFaces:
        payload = payload_for(image)
        cache_path = self._cache_path(payload["bytes"])
        cached = self._load(cache_path)
        if cached is not None:
            return cached

        service = self.service()
        assert self._recorder is not None
        self._recorder.last_faces = []
        self._recorder.second_look = False
        self.model_calls += 1
        try:
            detected = await service.detect_faces(payload)
        except HTTPException as exc:
            result = ImageFaces(
                embeddings=np.zeros((0, 512), np.float32),
                bboxes=np.zeros((0, 4), np.float32),
                det_scores=np.zeros((0,), np.float32),
                width=0,
                height=0,
                error=str(getattr(exc, "detail", exc)),
            )
            self._store(cache_path, result)
            return result

        raw = [f for f in self._recorder.last_faces if f.embedding is not None]
        if len(raw) != len(detected):
            raise RuntimeError(
                f"Recorder saw {len(raw)} faces but detect_faces returned "
                f"{len(detected)} for {image.rel}"
            )
        for r, d in zip(raw, detected):
            if not np.allclose(np.asarray(r.embedding, float).ravel(), d.embedding):
                raise RuntimeError(f"Recorder/service embedding mismatch: {image.rel}")

        dim = raw[0].embedding.size if raw else 512
        h, w = self._recorder.last_shape[:2]
        result = ImageFaces(
            embeddings=np.array(
                [np.asarray(f.embedding, np.float32).ravel() for f in raw], np.float32
            ).reshape(-1, dim),
            bboxes=np.array(
                [np.asarray(f.bbox, np.float32) for f in raw], np.float32
            ).reshape(-1, 4),
            det_scores=np.array([float(f.det_score) for f in raw], np.float32),
            width=int(w),
            height=int(h),
            second_look=self._recorder.second_look,
        )
        self._store(cache_path, result)
        return result

    def is_cached(self, image: LabelledImage) -> bool:
        return (
            image.rel in self._mem or self._cache_path(image.path.read_bytes()).exists()
        )

    async def extract_all(
        self, images: list[LabelledImage], quiet: bool = False
    ) -> dict[str, ImageFaces]:
        todo = [i for i in images if i.rel not in self._mem]
        start = time.monotonic()
        for n, image in enumerate(todo, 1):
            self._mem[image.rel] = await self._extract_one(image)
            self.images_seen += 1
            if quiet:
                if self.images_seen % 250 == 0:
                    print(
                        f"[extract] {self.images_seen} images "
                        f"({self.model_calls} model calls)",
                        flush=True,
                    )
            elif n % 250 == 0 or n == len(todo):
                rate = n / max(time.monotonic() - start, 1e-9)
                print(
                    f"[extract] {n}/{len(todo)} images "
                    f"({self.model_calls} model calls, {rate:.1f} img/s)",
                    flush=True,
                )
        return {i.rel: self._mem[i.rel] for i in images}


@dataclass
class ParityResult:
    identities_checked: int
    max_abs_diff: float
    fte_agreements: int
    failures: list[str]


async def parity_check(
    extractor: Extractor,
    gallery: dict[str, list[LabelledImage]],
    faces: dict[str, ImageFaces],
    n_samples: int,
    seed: int,
) -> ParityResult:
    """Compare the real ``compute_average_embedding`` with strategy ``current``."""
    from .strategies import enroll

    rng = np.random.default_rng(seed)
    identities = sorted(gallery)
    if not identities or n_samples <= 0:
        return ParityResult(0, 0.0, 0, [])
    sample = rng.choice(identities, size=min(n_samples, len(identities)), replace=False)

    service = extractor.service()
    max_diff = 0.0
    fte_ok = 0
    failures: list[str] = []
    for identity in sample.tolist():
        imgs = gallery[identity]
        ours = enroll("current", [faces[i.rel] for i in imgs])
        try:
            real = await service.compute_average_embedding(
                [payload_for(i) for i in imgs]
            )
        except HTTPException:
            if ours is None:
                fte_ok += 1
            else:
                failures.append(f"{identity}: prod refused enrollment, harness did not")
            continue
        if ours is None:
            failures.append(f"{identity}: harness refused enrollment, prod did not")
            continue
        diff = float(np.max(np.abs(np.asarray(real, np.float64) - ours[0])))
        max_diff = max(max_diff, diff)
        if diff > 1e-4:
            failures.append(f"{identity}: max |diff| {diff:.2e}")
    return ParityResult(len(sample), max_diff, fte_ok, failures)


def run(coro: Any) -> Any:
    return asyncio.run(coro)
