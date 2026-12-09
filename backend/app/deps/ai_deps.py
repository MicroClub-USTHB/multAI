from functools import lru_cache

from app.service.face_embedding import FaceEmbeddingService


@lru_cache(maxsize=1)
def get_face_embedding_service() -> FaceEmbeddingService:
    """Return the process-wide face service. The model loads on first use."""

    return FaceEmbeddingService()
