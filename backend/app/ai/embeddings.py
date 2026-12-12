import gc
import logging
from threading import Lock
from typing import Any, Optional

from fastapi import status
import torch

from app.ai.memory_manager import model_memory_manager
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


class LocalEmbeddingService:
    """Lazy-loaded CPU-compatible local SentenceTransformer embedding generator."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._models: dict[str, Any] = {}
        model_memory_manager.register("minilm", self.unload)

    def unload(self) -> None:
        with self._lock:
            if self._models:
                self._models.clear()
                gc.collect()

    def _get_model(self, model_name: str, settings: Settings) -> Any:
        if model_name in self._models:
            return self._models[model_name]
        model_memory_manager.before_load("minilm", settings)
        with self._lock:
            if model_name in self._models:
                return self._models[model_name]
            try:
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(model_name, device="cpu")
                model.eval()
                self._models[model_name] = model
                return model
            except Exception as exc:
                logger.warning(
                    "Unable to load embedding model %s: %s",
                    model_name,
                    type(exc).__name__,
                )
                raise AppError(
                    message=f"Local embedding model could not be loaded ({type(exc).__name__}).",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    error_code="EMBEDDING_MODEL_UNAVAILABLE",
                ) from exc

    def embed_texts(
        self,
        texts: list[str],
        *,
        settings: Optional[Settings] = None,
    ) -> list[list[float]]:
        resolved = settings or get_settings()
        if not texts:
            return []
        cleaned = [t.strip() for t in texts]
        if any(not t for t in cleaned):
            raise AppError(
                message="Cannot generate embeddings for empty text.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="EMPTY_EMBEDDING_TEXT",
            )

        model = self._get_model(resolved.EMBEDDING_MODEL_NAME, resolved)
        try:
            with torch.inference_mode():
                vectors = model.encode(cleaned, normalize_embeddings=True)
        except Exception as exc:
            raise AppError(
                message=f"Embedding generation failed ({type(exc).__name__}).",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="EMBEDDING_GENERATION_FAILED",
            ) from exc

        results: list[list[float]] = []
        expected_dim = resolved.EMBEDDING_DIMENSION
        for vec in vectors:
            as_list = [float(x) for x in vec]
            if len(as_list) != expected_dim:
                raise AppError(
                    message=f"Unexpected embedding dimension {len(as_list)}; expected {expected_dim}.",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    error_code="EMBEDDING_DIMENSION_MISMATCH",
                )
            results.append(as_list)
        return results

    def embed_query(
        self,
        query: str,
        *,
        settings: Optional[Settings] = None,
    ) -> list[float]:
        vectors = self.embed_texts([query], settings=settings)
        return vectors[0]


embedding_service = LocalEmbeddingService()
