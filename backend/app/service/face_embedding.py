from __future__ import annotations

import asyncio
import glob
import os
from collections.abc import AsyncIterable, AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import List, Literal, Optional, Sequence, Tuple, TypedDict, TypeVar

import cv2  # type: ignore
import numpy as np
import onnxruntime  # type: ignore[import-untyped]
from insightface.app import FaceAnalysis  # type: ignore[import-untyped]
from insightface.model_zoo import model_zoo  # type: ignore[import-untyped]
from insightface.utils import ensure_available  # type: ignore[import-untyped]
from app.core.config import settings
from app.core.cpu import available_cpus
from app.core.exceptions import AppException
from app.core.logger import logger
from fastapi import HTTPException
from app.service.face_second_look import second_look


BBox = tuple[int, int, int, int]
STANDARD_DETECTION_THRESHOLD = 0.5

T = TypeVar("T")


class FaceImagePayload(TypedDict):
    filename: str
    content_type: str
    bytes: bytes


class FaceStub:
    bbox: Tuple[float, float, float, float]
    det_score: float
    keypoints: List[Tuple[float, float]]
    gender: Optional[Literal["F", "M"]] = None
    age: Optional[int] = None
    embedding: Optional[np.ndarray] = None


@dataclass(frozen=True)
class DetectedFace:
    embedding: list[float]
    bbox: Tuple[float, float, float, float]
    det_score: float = 1.0
    # Size of the image the box was measured on, turned upright.
    image_width: int | None = None
    image_height: int | None = None


# InsightFace takes images in OpenCV's BGR order, as cv2.imdecode returns them:
# its detection and recognition models convert to RGB themselves
# (cv2.dnn.blobFromImage(..., swapRB=True)). Giving them RGB swaps red and blue
# for the models, which finds fewer faces and gives weaker embeddings.

# Only what matching needs: boxes and landmarks from detection, the embedding
# from recognition. The model pack also ships 3D landmarks, 2D landmarks and
# age/gender (~150 MB of weights): FaceAnalysis still opens all five files
# before discarding the ignored ones, so we skip these filenames before creating
# ONNX Runtime sessions.
FACE_MODEL_MODULES = ("detection", "recognition")
_IGNORED_PACK_MODELS = frozenset({"1k3d68.onnx", "2d106det.onnx", "genderage.onnx"})


class UndecodableImage(HTTPException):
    """Bytes that are not a readable image: trying again changes nothing."""

    def __init__(self, filename: str) -> None:
        super().__init__(
            status_code=400, detail=f"Cannot decode uploaded image {filename}"
        )


def _area(bbox: Tuple[float, float, float, float]) -> float:
    left, top, right, bottom = bbox
    return float((right - left) * (bottom - top))


NOT_ONE_PERSON = (
    "Your photos don't all look like the same person. Retake them with only you "
    "in the picture, in good light, without sunglasses, turning your head only "
    "a little."
)


def _require_one_person(embeddings: np.ndarray) -> None:
    """Every enrollment face must be close to every other one: averaged,
    different people make a template that finds each of them in event photos."""
    unit = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    farthest = float(1 - (unit @ unit.T).min())
    if farthest > settings.ENROLLMENT_SAME_PERSON_MAX_DISTANCE:
        logger.info("Enrollment refused: two photos are %.2f apart", farthest)
        raise AppException.bad_request(NOT_ONE_PERSON)


def decode_image(payload: FaceImagePayload) -> np.ndarray:
    """The image in BGR order, as the InsightFace models take it, turned
    upright from its EXIF orientation (OpenCV does that when decoding)."""

    buffer = np.frombuffer(payload["bytes"], dtype=np.uint8)
    image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)

    if image is None:
        raise UndecodableImage(payload["filename"])

    return image


class FaceEmbedding:
    def __init__(
        self,
        model_name: str | None = None,
        providers: Sequence[str] | None = None,
        ctx_id: int | None = None,
        det_size: Tuple[int, int] | None = None,
    ) -> None:
        self.model: FaceAnalysis | None = None
        self.model_name = model_name or settings.FACE_EMBEDDING_MODEL_NAME
        if providers is None:
            providers = tuple(
                p.strip()
                for p in settings.FACE_EMBEDDING_PROVIDERS.split(",")
                if p.strip()
            )
        self.providers = providers
        self.ctx_id = settings.FACE_EMBEDDING_CTX_ID if ctx_id is None else ctx_id
        if det_size is None:
            det_size = (
                settings.FACE_EMBEDDING_DET_WIDTH,
                settings.FACE_EMBEDDING_DET_HEIGHT,
            )
        self.det_size = det_size
        self._initialized = False

    @staticmethod
    def _session_options() -> onnxruntime.SessionOptions:
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = available_cpus()
        options.inter_op_num_threads = 1
        options.execution_mode = onnxruntime.ExecutionMode.ORT_SEQUENTIAL
        options.graph_optimization_level = (
            onnxruntime.GraphOptimizationLevel.ORT_ENABLE_ALL
        )
        return options

    def load_model(self) -> None:
        if self.model is not None:
            return

        # insightface's model_zoo.get_model() strips sess_options, and
        # FaceAnalysis.__init__() opens all 5 .onnx files before deleting the
        # unused ones. Route only the needed files through ModelRouter directly
        # so SessionOptions reach ORT and the ~150 MB of unused weights stay unloaded.
        onnxruntime.set_default_logger_severity(3)
        model_dir = ensure_available("models", self.model_name, root="~/.insightface")
        session_options = self._session_options()
        providers = list(self.providers)
        models: dict[str, object] = {}
        for onnx_file in sorted(glob.glob(os.path.join(model_dir, "*.onnx"))):
            if os.path.basename(onnx_file) in _IGNORED_PACK_MODELS:
                continue
            model = model_zoo.ModelRouter(onnx_file).get_model(
                providers=providers,
                sess_options=session_options,
            )
            if model is None:
                continue
            if model.taskname in FACE_MODEL_MODULES and model.taskname not in models:
                models[model.taskname] = model
            else:
                del model
        missing = {"detection", "recognition"} - models.keys()
        if missing:
            raise RuntimeError(
                f"Model(s) {', '.join(sorted(missing))} not found in {model_dir}"
            )

        analysis = FaceAnalysis.__new__(FaceAnalysis)
        analysis.model_dir = model_dir
        analysis.models = models
        analysis.det_model = models["detection"]
        self.model = analysis
        print("[FaceEmbedding] model loaded!")

    def init_model(self) -> None:
        if self.model is None:
            raise ValueError("Model not loaded")

        if self._initialized:
            return

        self.model.prepare(ctx_id=self.ctx_id, det_size=self.det_size)  # type: ignore
        self._initialized = True
        print("[FaceEmbedding] model initialized")

    def prepare(self) -> None:
        self.load_model()
        self.init_model()

    def embed(self, image: np.ndarray, bboxes: Sequence[BBox]) -> list[float]:
        if not bboxes:
            raise ValueError("No faces to embed")

        if self.model is None or not self._initialized:
            raise RuntimeError("Model not ready. Call `prepare()` first.")

        faces: list[FaceStub] = self.model.get(image)  # type: ignore

        if not faces:
            raise ValueError("No faces detected by the model")

        x1, y1, x2, y2 = bboxes[0]  # type: ignore
        target_cx = (x1 + x2) / 2
        target_cy = (y1 + y2) / 2

        best_face: Optional[FaceStub] = None
        best_dist = float("inf")

        for face in faces:
            fx1, fy1, fx2, fy2 = face.bbox
            cx = (fx1 + fx2) / 2
            cy = (fy1 + fy2) / 2

            dist = np.sqrt((cx - target_cx) ** 2 + (cy - target_cy) ** 2)

            if dist < best_dist:
                best_dist = dist
                best_face = face

        if best_face is None or best_face.embedding is None:
            raise ValueError("Failed to generate embedding for selected face")

        embedding = best_face.embedding.flatten()
        return embedding.tolist()


class FaceEmbeddingService:
    """Shared face model, loaded on first use.

    The API process only needs it for enrolment, so holding ~600 MB of weights
    from startup is waste. Inference is serialised too: one run already holds
    most of the container's memory.
    """

    _ready: bool = False
    _inference_slot: asyncio.Semaphore | None = None
    # An attribute so the evaluation harness can record what it returns.
    second_look = staticmethod(second_look)
    _slot_loop: asyncio.AbstractEventLoop | None = None

    def __init__(self, face_embedding: FaceEmbedding | None = None) -> None:
        self.face_embedding = face_embedding or FaceEmbedding()
        self._ready = False
        self._inference_slot = None
        self._slot_loop = None

    def prepare(self) -> None:
        if self._ready:
            return
        self.face_embedding.prepare()
        self._ready = True

    def _slot(self) -> asyncio.Semaphore:
        # A Semaphore binds to the loop it first waits on; recreate it if the
        # service is reused from another loop (tests, the eval harness).
        loop = asyncio.get_running_loop()
        if self._inference_slot is None or self._slot_loop is not loop:
            self._inference_slot = asyncio.Semaphore(1)
            self._slot_loop = loop
        return self._inference_slot

    @staticmethod
    async def _blocking(fn: Callable[..., T], *args: object) -> T:
        # A thread cannot be cancelled. If the caller is cancelled, keep the
        # inference slot until the thread actually ends: a second cancellation
        # must not cancel the future we are waiting on.
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(None, fn, *args)
        try:
            return await asyncio.shield(future)
        except asyncio.CancelledError:
            while not future.done():
                try:
                    await asyncio.shield(future)
                except asyncio.CancelledError:
                    continue
                except Exception:
                    break
            if future.done() and not future.cancelled():
                future.exception()  # mark retrieved; cancellation still wins
            raise

    async def _run_model(self, image: np.ndarray) -> list[FaceStub]:
        async with self._slot():
            if not self._ready:
                # Loading the weights takes seconds; keep it off the loop.
                await self._blocking(self.prepare)
            model = self.face_embedding.model
            if model is None:
                raise RuntimeError("Model is not initialized")
            return await self._blocking(model.get, image)  # type: ignore

    async def _run_second_look(self, image: np.ndarray) -> list[FaceStub]:
        async with self._slot():
            if not self._ready:
                await self._blocking(self.prepare)
            model = self.face_embedding.model
            if model is None:
                raise RuntimeError("Model is not initialized")
            return await self._blocking(self.second_look, model, image)

    async def _run_payload(self, payload: FaceImagePayload) -> list[FaceStub]:
        # Decode inside the slot for enrollment so concurrent callers do not
        # keep decoded bitmaps in memory while waiting on inference.
        async with self._slot():
            if not self._ready:
                await self._blocking(self.prepare)
            model = self.face_embedding.model
            if model is None:
                raise RuntimeError("Model is not initialized")

            def _decode_and_run() -> list[FaceStub]:
                image = self._decode_image(payload)
                return model.get(image)  # type: ignore

            return await self._blocking(_decode_and_run)

    async def compute_average_embedding(
        self,
        payloads: Sequence[FaceImagePayload],
    ) -> list[float]:
        async def iter_payloads() -> AsyncIterator[FaceImagePayload]:
            for payload in payloads:
                yield payload

        return await self.compute_average_embedding_stream(iter_payloads())

    async def compute_average_embedding_stream(
        self,
        payloads: AsyncIterable[FaceImagePayload],
    ) -> list[float]:

        has_payload = False
        embeddings: list[np.ndarray] = []

        async for payload in payloads:
            has_payload = True
            faces = await self._run_payload(payload)

            if not faces:
                raise AppException.bad_request(
                    f"No faces detected in image {payload['filename']}"
                )

            # The member is the one in front: somebody behind them can come
            # first in the detector's list.
            face = max(faces, key=lambda f: _area(f.bbox))

            if face.embedding is None:
                raise AppException.bad_request(
                    f"Failed to generate embedding for {payload['filename']}"
                )

            embeddings.append(face.embedding.astype(np.float32))

        if not has_payload:
            raise AppException.bad_request(
                "At least one image is required for enrollment"
            )

        stacked = np.stack(embeddings, axis=0)
        _require_one_person(stacked)
        averaged = np.mean(stacked, axis=0)

        return averaged.astype(float).tolist()

    async def compute_event_embedding(
        self,
        payloads: Sequence[FaceImagePayload],
    ) -> dict[str, list[list[float]]]:

        if not payloads:
            raise AppException.bad_request("At least one image is required")

        results: dict[str, list[list[float]]] = {}

        for payload in payloads:
            try:
                image = await asyncio.to_thread(self._decode_image, payload)
                faces = await self._run_model(image)

                results[payload["filename"]] = [
                    face.embedding.flatten().tolist()
                    for face in faces
                    if face.embedding is not None
                ]

            except Exception as e:
                print(f"[FaceEmbeddingService] Skipping {payload['filename']}: {e}")
                results[payload["filename"]] = []

        return results

    async def detect_faces(
        self,
        payload: FaceImagePayload,
        look_again: bool = True,
        *,
        second_look_only: bool = False,
    ) -> list[DetectedFace]:
        """look_again: also try the second look when no face is found.
        second_look_only: skip the initial 640x640 pass (already ran on check 1)."""
        # Decode and inference both run off the event loop.
        image = await asyncio.to_thread(self._decode_image, payload)
        if second_look_only:
            faces = await self._run_second_look(image)
        else:
            faces = await self._run_model(image)
            if not faces and look_again:
                faces = await self._run_second_look(image)

        height, width = image.shape[:2]
        detected: list[DetectedFace] = []
        for face in faces:
            if face.embedding is None:
                continue
            embedding = face.embedding.astype(float).flatten().tolist()
            detected.append(
                DetectedFace(
                    embedding=embedding,
                    bbox=face.bbox,
                    det_score=float(face.det_score),
                    image_width=width,
                    image_height=height,
                )
            )

        return detected

    async def check_enrollment_photo(
        self, load: Callable[[], Awaitable[FaceImagePayload]]
    ) -> "PhotoCheck":
        """Issue #148: is this one photo good enough to enrol with? Nothing is
        stored. Same model as enrolment, and the same single inference slot.

        ``load`` reads the photo once it is its turn, so that waiting checks
        hold nothing."""
        async with self._slot():
            payload = await load()
            if not self._ready:
                await self._blocking(self.prepare)
            return await self._blocking(self._check_enrollment_photo_sync, payload)

    def _check_enrollment_photo_sync(self, payload: FaceImagePayload) -> "PhotoCheck":
        image = self._decode_image(payload)
        if self.face_embedding.model is None:
            raise RuntimeError("Model is not initialized")
        faces: list[FaceStub] = self.face_embedding.model.get(image)  # type: ignore
        boxes = [tuple(float(v) for v in face.bbox) for face in faces if face.embedding is not None]
        return assess_enrollment_photo(image, boxes)  # type: ignore[arg-type]

    def _decode_image(self, payload: FaceImagePayload) -> np.ndarray:
        return decode_image(payload)


@dataclass
class PhotoCheck:
    ok: bool
    reason: str | None = None


# A face must fill at least this share of the photo's shorter side.
MIN_FACE_SHARE = 0.12
# Mean brightness (0-255) of the face below which the photo is too dark.
MIN_FACE_BRIGHTNESS = 45.0
# Variance of the Laplacian of the face below which it is blurry.
MIN_FACE_SHARPNESS = 25.0


def assess_enrollment_photo(
    image: np.ndarray, boxes: Sequence[Tuple[float, float, float, float]]
) -> PhotoCheck:
    """The rules behind the enrolment photo check, apart from the model so they
    can be tested: exactly one face, big enough, lit enough and sharp enough."""
    if not boxes:
        return PhotoCheck(ok=False, reason="no_face")
    if len(boxes) > 1:
        return PhotoCheck(ok=False, reason="multiple_faces")

    height, width = image.shape[:2]
    x1, y1, x2, y2 = boxes[0]
    face_side = min(x2 - x1, y2 - y1)
    if face_side < MIN_FACE_SHARE * min(width, height):
        return PhotoCheck(ok=False, reason="face_too_small")

    left, top = max(int(x1), 0), max(int(y1), 0)
    right, bottom = min(int(x2), width), min(int(y2), height)
    crop = image[top:bottom, left:right]
    if crop.size == 0:
        return PhotoCheck(ok=False, reason="face_too_small")
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    if float(gray.mean()) < MIN_FACE_BRIGHTNESS:
        return PhotoCheck(ok=False, reason="too_dark")
    if float(cv2.Laplacian(gray, cv2.CV_64F).var()) < MIN_FACE_SHARPNESS:
        return PhotoCheck(ok=False, reason="blurry")
    return PhotoCheck(ok=True)
