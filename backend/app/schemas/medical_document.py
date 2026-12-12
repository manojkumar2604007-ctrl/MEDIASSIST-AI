from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.medical_document import (
    DocumentStatus,
    DocumentType,
    ExtractionMethod,
    FieldReviewStatus,
    OcrJobStatus,
)


def _clean_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class DocumentMetadataUpdateRequest(BaseModel):
    document_title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("document_title")
    @classmethod
    def clean_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Document title must be at least 2 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class DocumentProcessRequest(BaseModel):
    reprocess: bool = False
    language: Optional[str] = Field(default=None, min_length=2, max_length=16)

    @field_validator("language")
    @classmethod
    def clean_language(cls, value: Optional[str]) -> Optional[str]:
        cleaned = _clean_optional(value)
        return cleaned.lower() if cleaned else None


class FieldCorrectRequest(BaseModel):
    corrected_value: str = Field(..., min_length=1, max_length=1000)

    @field_validator("corrected_value")
    @classmethod
    def clean_corrected_value(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Corrected value cannot be empty.")
        return cleaned


class CompleteDocumentReviewRequest(BaseModel):
    review_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("review_notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class DocumentOcrJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    processing_status: OcrJobStatus
    processing_engine: str
    processing_started_at: Optional[datetime] = None
    processing_completed_at: Optional[datetime] = None
    processing_duration_ms: Optional[int] = None
    retry_count: int
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DocumentExtractedPageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    ocr_job_id: UUID
    page_number: int
    extracted_text: str
    extraction_method: ExtractionMethod
    confidence_score: Optional[float] = None
    language: str
    created_at: datetime


class DocumentExtractedFieldResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    field_name: str
    extracted_value: str
    source_page: int
    extraction_method: ExtractionMethod
    confidence_score: Optional[float] = None
    review_status: FieldReviewStatus
    reviewed_by_user_id: Optional[UUID] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    corrected_value: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class MedicalDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    patient_name: str
    uploaded_by_user_id: UUID
    uploaded_by_name: str
    uploaded_by_role: str
    encounter_id: Optional[UUID] = None
    document_type: DocumentType
    document_title: str
    description: Optional[str] = None
    original_filename: str
    mime_type: str
    file_size: int
    page_count: Optional[int] = None
    document_status: DocumentStatus
    review_notes: Optional[str] = None
    reviewed_by_user_id: Optional[UUID] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    uploaded_at: datetime
    updated_at: datetime
    archived_at: Optional[datetime] = None
    latest_ocr_job: Optional[DocumentOcrJobResponse] = None
    extracted_fields_count: int = 0
    pending_fields_count: int = 0


class MedicalDocumentDetailResponse(MedicalDocumentResponse):
    ocr_jobs: list[DocumentOcrJobResponse] = Field(default_factory=list)
    extracted_pages: list[DocumentExtractedPageResponse] = Field(default_factory=list)
    extracted_fields: list[DocumentExtractedFieldResponse] = Field(default_factory=list)


class MedicalDocumentListData(BaseModel):
    documents: list[MedicalDocumentResponse]
    total: int


class DocumentDownloadUrlData(BaseModel):
    document_id: UUID
    signed_url: str
    expires_in_seconds: int
    mime_type: str
    original_filename: str


class DocumentExtractedTextListData(BaseModel):
    document_id: UUID
    pages: list[DocumentExtractedPageResponse]
    total: int


class DocumentExtractedFieldListData(BaseModel):
    document_id: UUID
    fields: list[DocumentExtractedFieldResponse]
    total: int


class DocumentOcrCapabilityData(BaseModel):
    tesseract_available: bool
    tesseract_version: Optional[str] = None
    installed_languages: list[str] = Field(default_factory=list)
    digital_pdf_extraction_available: bool = True
    message: str
