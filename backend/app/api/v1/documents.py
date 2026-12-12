from typing import Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    File,
    Form,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_doctor, require_patient
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.medical_document import (
    DocumentStatus,
    DocumentType,
    FieldReviewStatus,
)
from app.models.user import User
from app.schemas.clinical_diagnostics import ScopedConsentedPatientListData
from app.schemas.medical_document import (
    CompleteDocumentReviewRequest,
    DocumentDownloadUrlData,
    DocumentExtractedFieldListData,
    DocumentExtractedFieldResponse,
    DocumentExtractedTextListData,
    DocumentMetadataUpdateRequest,
    DocumentOcrCapabilityData,
    DocumentOcrJobResponse,
    DocumentProcessRequest,
    FieldCorrectRequest,
    MedicalDocumentDetailResponse,
    MedicalDocumentListData,
    MedicalDocumentResponse,
)
from app.schemas.system import ApiResponse
from app.services.medical_document_service import (
    MedicalDocumentService,
    get_medical_document_storage_service,
)
from app.services.storage_service import SupabaseStorageService

router = APIRouter(prefix="/documents", tags=["Medical Documents & OCR"])


@router.get(
    "/capabilities",
    response_model=ApiResponse[DocumentOcrCapabilityData],
    summary="Report runtime PDF text extraction and Tesseract OCR availability",
)
def get_ocr_capabilities(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentOcrCapabilityData]:
    data = MedicalDocumentService(db, settings=settings).get_ocr_capabilities()
    return ApiResponse(
        success=True,
        message="OCR capabilities retrieved.",
        data=data,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[MedicalDocumentDetailResponse],
    summary="Upload a private medical document (PDF, JPG, JPEG, PNG, or TIFF up to 15 MB)",
)
async def upload_medical_document(
    file: UploadFile = File(...),
    document_type: DocumentType = Form(...),
    document_title: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    patient_user_id: Optional[UUID] = Form(default=None),
    encounter_id: Optional[UUID] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_medical_document_storage_service),
) -> ApiResponse[MedicalDocumentDetailResponse]:
    data = await MedicalDocumentService(db, storage=storage).upload_document(
        current_user=current_user,
        file=file,
        document_type=document_type,
        document_title=document_title,
        description=description,
        patient_user_id=patient_user_id,
        encounter_id=encounter_id,
    )
    return ApiResponse(
        success=True,
        message="Medical document uploaded successfully.",
        data=data,
    )


@router.get(
    "/patient/me",
    response_model=ApiResponse[MedicalDocumentListData],
    summary="List medical documents belonging to the authenticated patient",
)
def list_my_medical_documents(
    document_type: Optional[DocumentType] = Query(default=None),
    document_status: Optional[DocumentStatus] = Query(default=None),
    include_archived: bool = Query(default=False),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentListData]:
    data = MedicalDocumentService(db).list_patient_documents(
        patient_user=current_user,
        document_type=document_type,
        document_status=document_status,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="Patient medical documents retrieved.",
        data=data,
    )


@router.get(
    "/patient/me/{document_id}",
    response_model=ApiResponse[MedicalDocumentDetailResponse],
    summary="Get full document details, extracted pages, and fields for authenticated patient",
)
def get_my_medical_document_detail(
    document_id: UUID,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentDetailResponse]:
    data = MedicalDocumentService(db).get_patient_document_detail(
        patient_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Medical document details retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients",
    response_model=ApiResponse[ScopedConsentedPatientListData],
    summary="List patients who have granted active consent covering medical documents",
)
def list_document_authorized_patients(
    search: Optional[str] = Query(default=None, max_length=150),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[ScopedConsentedPatientListData]:
    data = MedicalDocumentService(db).list_authorized_patients_for_doctor(
        doctor_user=current_user,
        search=search,
    )
    return ApiResponse(
        success=True,
        message="Authorized patients retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients/{patient_user_id}",
    response_model=ApiResponse[MedicalDocumentListData],
    summary="List consented medical documents for a patient",
)
def list_doctor_patient_documents(
    patient_user_id: UUID,
    document_type: Optional[DocumentType] = Query(default=None),
    document_status: Optional[DocumentStatus] = Query(default=None),
    include_archived: bool = Query(default=False),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentListData]:
    data = MedicalDocumentService(db).list_doctor_patient_documents(
        doctor_user=current_user,
        patient_user_id=patient_user_id,
        document_type=document_type,
        document_status=document_status,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="Patient medical documents retrieved.",
        data=data,
    )


@router.get(
    "/doctor/{document_id}",
    response_model=ApiResponse[MedicalDocumentDetailResponse],
    summary="Get full document details, extracted text, and candidate fields for consented clinician",
)
def get_doctor_medical_document_detail(
    document_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentDetailResponse]:
    data = MedicalDocumentService(db).get_doctor_document_detail(
        doctor_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Medical document details retrieved.",
        data=data,
    )


@router.get(
    "/{document_id}/download-url",
    response_model=ApiResponse[DocumentDownloadUrlData],
    summary="Generate a short-lived signed URL for an authorized medical document",
)
def get_document_download_url(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_medical_document_storage_service),
) -> ApiResponse[DocumentDownloadUrlData]:
    data = MedicalDocumentService(db, storage=storage).get_download_signed_url(
        current_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Signed document download URL generated.",
        data=data,
    )


@router.patch(
    "/{document_id}/metadata",
    response_model=ApiResponse[MedicalDocumentResponse],
    summary="Update document title or optional description without overwriting original file",
)
def update_document_metadata(
    document_id: UUID,
    payload: DocumentMetadataUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentResponse]:
    data = MedicalDocumentService(db).update_metadata(
        current_user=current_user,
        document_id=document_id,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Document metadata updated.",
        data=data,
    )


@router.post(
    "/{document_id}/archive",
    response_model=ApiResponse[MedicalDocumentResponse],
    summary="Archive a medical document",
)
def archive_medical_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentResponse]:
    data = MedicalDocumentService(db).archive_document(
        current_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Medical document archived.",
        data=data,
    )


@router.post(
    "/{document_id}/process",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ApiResponse[DocumentOcrJobResponse],
    summary="Trigger database-backed digital PDF extraction and/or Tesseract OCR job",
)
def process_medical_document(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    payload: Optional[DocumentProcessRequest] = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_medical_document_storage_service),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentOcrJobResponse]:
    data = MedicalDocumentService(db, storage=storage, settings=settings).trigger_ocr_processing(
        current_user=current_user,
        document_id=document_id,
        background_tasks=background_tasks,
        reprocess=payload.reprocess if payload else False,
        language=payload.language if payload else None,
    )
    return ApiResponse(
        success=True,
        message="Document OCR processing job started.",
        data=data,
    )


@router.get(
    "/{document_id}/processing-status",
    response_model=ApiResponse[DocumentOcrJobResponse],
    summary="Get current OCR processing job status for a document",
)
def get_document_processing_status(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentOcrJobResponse]:
    data = MedicalDocumentService(db, settings=settings).get_processing_status(
        current_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="OCR processing status retrieved.",
        data=data,
    )


@router.post(
    "/{document_id}/retry",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ApiResponse[DocumentOcrJobResponse],
    summary="Retry a failed OCR processing job within retry bounds",
)
def retry_document_processing(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_medical_document_storage_service),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentOcrJobResponse]:
    data = MedicalDocumentService(db, storage=storage, settings=settings).retry_ocr_processing(
        current_user=current_user,
        document_id=document_id,
        background_tasks=background_tasks,
    )
    return ApiResponse(
        success=True,
        message="Failed OCR job queued for retry.",
        data=data,
    )


@router.get(
    "/{document_id}/extracted-text",
    response_model=ApiResponse[DocumentExtractedTextListData],
    summary="Get page-level extracted text for an authorized document",
)
def get_document_extracted_text(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentExtractedTextListData]:
    data = MedicalDocumentService(db).get_extracted_text(
        current_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Extracted document text retrieved.",
        data=data,
    )


@router.get(
    "/{document_id}/extracted-fields",
    response_model=ApiResponse[DocumentExtractedFieldListData],
    summary="Get candidate structured fields extracted from an authorized document",
)
def get_document_extracted_fields(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentExtractedFieldListData]:
    data = MedicalDocumentService(db).get_extracted_fields(
        current_user=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Extracted document candidate fields retrieved.",
        data=data,
    )


@router.post(
    "/{document_id}/fields/{field_id}/accept",
    response_model=ApiResponse[DocumentExtractedFieldResponse],
    summary="Accept an unverified extracted candidate field (verified consented doctor only)",
)
def accept_extracted_field(
    document_id: UUID,
    field_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentExtractedFieldResponse]:
    data = MedicalDocumentService(db).review_field(
        doctor_user=current_user,
        document_id=document_id,
        field_id=field_id,
        action=FieldReviewStatus.ACCEPTED,
    )
    return ApiResponse(
        success=True,
        message="Extracted field accepted.",
        data=data,
    )


@router.post(
    "/{document_id}/fields/{field_id}/correct",
    response_model=ApiResponse[DocumentExtractedFieldResponse],
    summary="Correct an extracted field while preserving original extracted_value",
)
def correct_extracted_field(
    document_id: UUID,
    field_id: UUID,
    payload: FieldCorrectRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentExtractedFieldResponse]:
    data = MedicalDocumentService(db).review_field(
        doctor_user=current_user,
        document_id=document_id,
        field_id=field_id,
        action=FieldReviewStatus.CORRECTED,
        corrected_value=payload.corrected_value,
    )
    return ApiResponse(
        success=True,
        message="Extracted field corrected and original OCR value preserved.",
        data=data,
    )


@router.post(
    "/{document_id}/fields/{field_id}/reject",
    response_model=ApiResponse[DocumentExtractedFieldResponse],
    summary="Reject an extracted candidate field",
)
def reject_extracted_field(
    document_id: UUID,
    field_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DocumentExtractedFieldResponse]:
    data = MedicalDocumentService(db).review_field(
        doctor_user=current_user,
        document_id=document_id,
        field_id=field_id,
        action=FieldReviewStatus.REJECTED,
    )
    return ApiResponse(
        success=True,
        message="Extracted field rejected.",
        data=data,
    )


@router.post(
    "/{document_id}/complete-review",
    response_model=ApiResponse[MedicalDocumentDetailResponse],
    summary="Mark document review completed (verified consented doctor only)",
)
def complete_document_review(
    document_id: UUID,
    payload: Optional[CompleteDocumentReviewRequest] = Body(default=None),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[MedicalDocumentDetailResponse]:
    data = MedicalDocumentService(db).complete_document_review(
        doctor_user=current_user,
        document_id=document_id,
        review_notes=payload.review_notes if payload else None,
    )
    return ApiResponse(
        success=True,
        message="Medical document review marked completed.",
        data=data,
    )
