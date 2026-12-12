from functools import lru_cache
import gc
import logging
import os
from threading import Lock
import time
from typing import Any, Optional

from fastapi import status
import torch

from app.ai.fundus.model_adapter import (
    FundusInferenceOutput,
    FundusModelAdapter,
    FundusModelDescriptor,
)
from app.ai.fundus.output_parser import parse_classification_logits
from app.ai.fundus.preprocessing import PreprocessedFundusTensor
from app.ai.memory_manager import model_memory_manager
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


def resolve_inference_device(configured_device: str) -> str:
    """Resolve torch execution device; never requires CUDA."""
    choice = (configured_device or "auto").strip().lower()
    if choice == "cuda":
        if torch.cuda.is_available():
            return "cuda"
        logger.warning(
            "FUNDUS_AI_DEVICE=cuda requested but CUDA is unavailable; falling back to cpu."
        )
        return "cpu"
    if choice == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return "cpu"


class HuggingFaceSwinv2FundusAdapter(FundusModelAdapter):
    """Thread-safe lazy singleton adapter for local Swinv2 fundus classification inference."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._lock = Lock()
        self._model: Any = None
        self._device_used: Optional[str] = None
        self._load_error: Optional[str] = None
        self._descriptor = FundusModelDescriptor(
            model_name=self.settings.FUNDUS_AI_MODEL_NAME,
            model_version=self.settings.FUNDUS_AI_MODEL_VERSION,
            preprocessing_version=self.settings.FUNDUS_AI_PREPROCESSING_VERSION,
            input_size=self.settings.FUNDUS_AI_INPUT_SIZE,
        )
        model_memory_manager.register("swinv2_fundus", self.unload)

    def unload(self) -> None:
        with self._lock:
            if self._model is not None:
                self._model = None
                self._device_used = None
                gc.collect()

    @property
    def descriptor(self) -> FundusModelDescriptor:
        return self._descriptor

    def _source_location(self) -> tuple[str, Optional[str]]:
        local_path = self.settings.FUNDUS_AI_MODEL_PATH.strip()
        if local_path:
            return local_path, None
        return self.settings.FUNDUS_AI_MODEL_NAME, (
            self.settings.FUNDUS_AI_MODEL_VERSION.strip() or None
        )

    def _has_local_weights_cached(self) -> bool:
        local_path = self.settings.FUNDUS_AI_MODEL_PATH.strip()
        if local_path:
            return os.path.isdir(local_path)
        try:
            from huggingface_hub import try_to_load_from_cache

            for filename in ("model.safetensors", "pytorch_model.bin"):
                hit = try_to_load_from_cache(
                    repo_id=self.settings.FUNDUS_AI_MODEL_NAME,
                    filename=filename,
                    revision=self.settings.FUNDUS_AI_MODEL_VERSION.strip() or None,
                )
                if isinstance(hit, str) and os.path.isfile(hit):
                    return True
        except Exception:
            return False
        return False

    def _ensure_loaded(self) -> tuple[Any, str]:
        if self._model is not None and self._device_used is not None:
            return self._model, self._device_used

        model_memory_manager.before_load("swinv2_fundus", self.settings)
        with self._lock:
            if self._model is not None and self._device_used is not None:
                return self._model, self._device_used

            source, revision = self._source_location()
            device = resolve_inference_device(self.settings.FUNDUS_AI_DEVICE)
            local_only = bool(self.settings.FUNDUS_AI_LOCAL_FILES_ONLY)

            if self.settings.FUNDUS_AI_MODEL_PATH.strip() and not os.path.isdir(source):
                self._load_error = (
                    f"Configured local FUNDUS_AI_MODEL_PATH does not exist: {source}"
                )
                raise AppError(
                    message="Fundus AI model weights could not be found at configured local path.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    error_code="FUNDUS_AI_MODEL_UNAVAILABLE",
                )

            try:
                from transformers import Swinv2ForImageClassification

                kwargs: dict[str, Any] = {
                    "local_files_only": local_only,
                }
                if revision:
                    kwargs["revision"] = revision

                model = Swinv2ForImageClassification.from_pretrained(source, **kwargs)
                model.to(device)
                model.eval()
            except AppError:
                raise
            except Exception as exc:
                self._load_error = type(exc).__name__
                logger.warning(
                    "Unable to load fundus AI model '%s': %s",
                    source,
                    type(exc).__name__,
                )
                raise AppError(
                    message=(
                        "Fundus AI model is currently unavailable for inference. "
                        "Verify model weights or offline cache availability."
                    ),
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    error_code="FUNDUS_AI_MODEL_UNAVAILABLE",
                ) from exc

            self._model = model
            self._device_used = device
            self._load_error = None
            return self._model, self._device_used

    def check_status(self) -> dict[str, Any]:
        resolved_device = resolve_inference_device(self.settings.FUNDUS_AI_DEVICE)
        loaded = self._model is not None
        local_path = self.settings.FUNDUS_AI_MODEL_PATH.strip()
        weights_cached = self._has_local_weights_cached()
        model_available = loaded or weights_cached or (
            not self.settings.FUNDUS_AI_LOCAL_FILES_ONLY and not local_path
        )
        return {
            "model_available": model_available,
            "model_loaded": loaded,
            "weights_cached": weights_cached,
            "local_files_only": bool(self.settings.FUNDUS_AI_LOCAL_FILES_ONLY),
            "configured_device": self.settings.FUNDUS_AI_DEVICE,
            "resolved_device": self._device_used or resolved_device,
            "cuda_available": bool(torch.cuda.is_available()),
            "last_load_error": self._load_error,
        }

    def predict(
        self, preprocessed: PreprocessedFundusTensor
    ) -> FundusInferenceOutput:
        model, device = self._ensure_loaded()
        started = time.perf_counter()
        tensor = None
        outputs = None
        logits = None
        try:
            tensor = preprocessed.pixel_values.to(device=device, dtype=torch.float32)
            with torch.inference_mode():
                outputs = model(pixel_values=tensor)
                logits = outputs.logits
            id2label = getattr(getattr(model, "config", None), "id2label", None)
            parsed = parse_classification_logits(logits, id2label=id2label)
        except AppError:
            raise
        except Exception as exc:
            logger.warning("Fundus AI inference execution failed: %s", type(exc).__name__)
            raise AppError(
                message="Fundus AI inference failed during execution.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="FUNDUS_AI_INFERENCE_FAILED",
            ) from exc
        finally:
            del tensor, outputs, logits

        elapsed_ms = max(1, int(round((time.perf_counter() - started) * 1000)))

        return FundusInferenceOutput(
            model_name=self._descriptor.model_name,
            model_version=self._descriptor.model_version,
            model_task=self._descriptor.model_task,
            preprocessing_version=preprocessed.preprocessing_version,
            device_used=device,
            inference_duration_ms=elapsed_ms,
            predictions=parsed,
            is_mocked=False,
        )


@lru_cache(maxsize=1)
def _get_singleton_fundus_adapter() -> HuggingFaceSwinv2FundusAdapter:
    return HuggingFaceSwinv2FundusAdapter(get_settings())


def get_fundus_model_adapter(
    settings: Optional[Settings] = None,
) -> HuggingFaceSwinv2FundusAdapter:
    """Return shared lazy fundus model adapter singleton for default settings."""
    if settings is not None:
        default_settings = get_settings()
        if (
            settings.FUNDUS_AI_MODEL_NAME != default_settings.FUNDUS_AI_MODEL_NAME
            or settings.FUNDUS_AI_MODEL_VERSION != default_settings.FUNDUS_AI_MODEL_VERSION
            or settings.FUNDUS_AI_MODEL_PATH != default_settings.FUNDUS_AI_MODEL_PATH
            or settings.FUNDUS_AI_LOCAL_FILES_ONLY != default_settings.FUNDUS_AI_LOCAL_FILES_ONLY
            or settings.FUNDUS_AI_DEVICE != default_settings.FUNDUS_AI_DEVICE
        ):
            return HuggingFaceSwinv2FundusAdapter(settings)
    return _get_singleton_fundus_adapter()
