from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from app.ai.fundus.preprocessing import PreprocessedFundusTensor
from app.models.fundus_ai import (
    FUNDUS_AI_LABEL_NOTICE,
    FUNDUS_AI_MEDICAL_DISCLAIMER,
)

SWINV2_GLAUCOMA_MODEL_NAME = "pamixsun/swinv2_tiny_for_glaucoma_classification"
SWINV2_GLAUCOMA_MODEL_VERSION = "a25a03d9ff23d6fbaf6cd7a329373253f4671c63"
SWINV2_GLAUCOMA_LIMITATIONS = (
    "Trained exclusively on retinal fundus photographs from the REFUGE glaucoma benchmark dataset; non-fundus inputs produce invalid results.",
    "Evaluates only binary glaucoma vs non-glaucoma classification; does not screen for diabetic retinopathy, AMD, retinal detachment, or other ocular conditions.",
    "Model card does not publish standalone numerical sensitivity/specificity/AUC figures and recommends fine-tuning on local clinical cohorts prior to clinical deployment.",
    "Designed strictly for clinician decision support and educational demonstration; never an autonomous medical diagnosis.",
)


@dataclass(frozen=True)
class FundusModelDescriptor:
    model_name: str = SWINV2_GLAUCOMA_MODEL_NAME
    model_version: str = SWINV2_GLAUCOMA_MODEL_VERSION
    model_task: str = "glaucoma_fundus_classification"
    architecture: str = "Swinv2ForImageClassification"
    license_name: str = "Apache-2.0"
    dataset_source: str = "REFUGE Challenge Dataset"
    output_classes: tuple[str, ...] = ("Non-glaucoma", "Glaucoma")
    preprocessing_version: str = "swinv2-512-rgb-v1"
    input_size: int = 512
    weight_size_mb: float = 105.24
    estimated_ram_mb: int = 450
    cpu_supported: bool = True
    published_metrics_note: str = (
        "Model card cites REFUGE benchmark performance qualitatively without numeric AUC/accuracy tables."
    )
    limitations: tuple[str, ...] = SWINV2_GLAUCOMA_LIMITATIONS
    disclaimer: str = FUNDUS_AI_MEDICAL_DISCLAIMER


@dataclass(frozen=True)
class ParsedClassScore:
    label: str
    score: Optional[float]
    rank_order: int
    classification_notice: str = FUNDUS_AI_LABEL_NOTICE
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FundusInferenceOutput:
    model_name: str
    model_version: str
    model_task: str
    preprocessing_version: str
    device_used: str
    inference_duration_ms: int
    predictions: list[ParsedClassScore]
    is_mocked: bool = False


class FundusModelAdapter(ABC):
    """Pluggable adapter interface for local fundus image analysis models."""

    @property
    @abstractmethod
    def descriptor(self) -> FundusModelDescriptor:
        raise NotImplementedError

    @abstractmethod
    def check_status(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def predict(
        self, preprocessed: PreprocessedFundusTensor
    ) -> FundusInferenceOutput:
        raise NotImplementedError
