from __future__ import annotations

import asyncio
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass
from typing import List, Literal, Optional, Sequence, Tuple, TypedDict

import cv2  # type: ignore
import numpy as np
from insightface.app import FaceAnalysis  # type: ignore[import-untyped]
from app.core.config import settings
from app.core.exceptions import AppException
from fastapi import HTTPException
from app.service.face_second_look import second_look


BBox = tuple[int, int, int, int]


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
    # Size of the image the box was measured on, turned upright.
    image_width: int | None = None
    image_height: int | None = None


# InsightFace takes images in OpenCV's BGR order, as cv2.imdecode returns them:
# its detection and recognition models convert to RGB themselves
# (cv2.dnn.blobFromImage(..., swapRB=True)). Giving them RGB swaps red and blue
# for the models, which finds fewer faces and gives weaker embeddings.

# Only what matching needs: boxes and landmarks from detection, the embedding
# from recognition. The model pack also ships 3D landmarks, 2D landmarks and
# age/gender, which would otherwise run on every face for nothing (~150 MB of
# weights, and the 3D landmarks alone cost half as much as recognition).
FACE_MODEL_MODULES = ("detection", "recognition")


class UndecodableImage(HTTPException):
    """Bytes that are not a readable image: trying again changes nothing."""

    def __init__(self, filename: str) -> None:
        super().__init__(
            status_code=400, detail=f"Cannot decode uploaded image {filename}"
        )


def _area(bbox: Tuple[float, float, float, float]) -> float:
    left, top, right, bottom = bbox
    return float((right - left) * (bottom - top))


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

    def load_model(self) -> None:
        if self.model is not None:
            return

        self.model = FaceAnalysis(
            name=self.model_name,
            providers=list(self.providers),
            allowed_modules=list(FACE_MODEL_MODULES),
        )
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
    # An attribute so the evaluation harness can record what it returns.
    second_look = staticmethod(second_look)

    def __init__(self, face_embedding: FaceEmbedding | None = None) -> None:
        self.face_embedding = face_embedding or FaceEmbedding()
        self.face_embedding.prepare()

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
            # Decoding a large image takes ~100 ms; keep it off the event loop.
            image = await asyncio.to_thread(self._decode_image, payload)

            if self.face_embedding.model is None:
                raise RuntimeError("Model is not initialized")
            faces: list[FaceStub] = await asyncio.to_thread(  # type: ignore
                self.face_embedding.model.get,
                image,  # type: ignore
            )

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
                image = self._decode_image(payload)

                if self.face_embedding.model is None:
                    raise RuntimeError("Model is not initialized")
                faces: list[FaceStub] = await asyncio.to_thread(  # type: ignore
                    self.face_embedding.model.get,
                    image,  # type: ignore
                )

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
    ) -> list[DetectedFace]:
        """look_again: also try the second look when no face is found."""
        # Decode and inference both run off the event loop (inference already
        # did; decoding used to block it for ~100 ms per large photo).
        return await asyncio.to_thread(self._detect_faces_sync, payload, look_again)

    def _detect_faces_sync(
        self, payload: FaceImagePayload, look_again: bool
    ) -> list[DetectedFace]:
        image = self._decode_image(payload)

        if self.face_embedding.model is None:
            raise RuntimeError("Model is not initialized")
        faces: list[FaceStub] = self.face_embedding.model.get(image)  # type: ignore
        if not faces and look_again:
            faces = self.second_look(self.face_embedding.model, image)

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
                    image_width=width,
                    image_height=height,
                )
            )

        return detected

    async def check_enrollment_photo(self, payload: FaceImagePayload) -> "PhotoCheck":
        """Issue #148: is this one photo good enough to enrol with? Nothing is
        stored. Same model as enrolment."""
        return await asyncio.to_thread(self._check_enrollment_photo_sync, payload)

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
