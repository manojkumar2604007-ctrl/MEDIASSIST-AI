from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.fundus_ai import (
    FUNDUS_AI_LABEL_NOTICE,
    FundusAiProcessingStatus,
    FundusAiReviewStatus,
)


def _clean_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class FundusAiCapabilitiesResponse(BaseModel):
    model_available: bool
    model_loaded: bool
    weights_cached: bool
    local_files_only: bool
    model_name: str
    model_version: str
    model_task: str
    architecture: str
    license_name: str
    dataset_source: str
    output_classes: list[str]
    preprocessing_version: str
    input_size: int
    weight_size_mb: float
    estimated_ram_mb: int
    cpu_supported: bool
    configured_device: str
    resolved_device: str
    cuda_available: bool
    execution_mode: str = "LOCAL_BACKEND_INFERENCE"
    published_metrics_note: str
    limitations: list[str]
    label_notice: str = FUNDUS_AI_LABEL_NOTICE
    disclaimer: str


class FundusAiPredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_id: UUID
    prediction_label: str
    prediction_score: Optional[float] = None
    prediction_metadata: Optional[dict[str, Any]] = None
    classification_notice: str = FUNDUS_AI_LABEL_NOTICE
    created_at: datetime


class FundusAiReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_id: UUID
    reviewer_user_id: UUID
    reviewer_name: str
    review_status: FundusAiReviewStatus
    reviewer_notes: Optional[str] = None
    reviewed_at: datetime
    created_at: datetime


class FundusAiReviewCreateRequest(BaseModel):
    review_status: FundusAiReviewStatus
    reviewer_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("reviewer_notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_notes_for_rejection_or_review(self) -> "FundusAiReviewCreateRequest":
        if self.review_status in {
            FundusAiReviewStatus.REJECTED,
            FundusAiReviewStatus.REQUIRES_FURTHER_REVIEW,
        } and not self.reviewer_notes:
            raise ValueError(
                "Clinician notes are required when rejecting an AI prediction or requesting further review."
            )
        return self


class FundusAiAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    fundus_image_id: UUID
    patient_user_id: UUID
    patient_name: str
    requested_by_user_id: UUID
    requested_by_name: str
    requested_by_role: str
    eye_side: str
    image_type: str
    original_filename: str
    image_width: int
    image_height: int
    image_uploaded_at: datetime
    model_name: str
    model_version: str
    model_task: str
    processing_status: FundusAiProcessingStatus
    preprocessing_version: str
    device_used: Optional[str] = None
    inference_duration_ms: Optional[int] = None
    label_notice: str = FUNDUS_AI_LABEL_NOTICE
    disclaimer_text: str
    primary_prediction_label: Optional[str] = None
    primary_prediction_score: Optional[float] = None
    predictions: list[FundusAiPredictionResponse] = Field(default_factory=list)
    reviews: list[FundusAiReviewResponse] = Field(default_factory=list)
    current_review_status: FundusAiReviewStatus = FundusAiReviewStatus.PENDING
    latest_reviewer_notes: Optional[str] = None
    latest_reviewed_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FundusAiAnalysisListData(BaseModel):
    analyses: list[FundusAiAnalysisResponse]
    total: int
