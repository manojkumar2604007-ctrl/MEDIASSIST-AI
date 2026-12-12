from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_doctor
from app.core.database import get_db
from app.models.user import User
from app.models.verification import VerificationDocumentType
from app.schemas.system import ApiResponse
from app.schemas.verification import (
    DoctorVerificationHistoryData,
    DoctorVerificationMeData,
    VerificationApplicationResponse,
    VerificationDocumentResponse,
    VerificationDocumentSignedUrlResponse,
    VerificationSubmitRequest,
)
from app.services.storage_service import SupabaseStorageService
from app.services.verification_service import (
    VerificationService,
    get_verification_storage_service,
)

router = APIRouter(prefix="/verification/doctor", tags=["Doctor Verification"])


@router.post(
    "/submit",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[VerificationApplicationResponse],
    summary="Submit or resubmit a doctor verification application",
)
def submit_doctor_verification(
    payload: Optional[VerificationSubmitRequest] = Body(default=None),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationApplicationResponse]:
    data = VerificationService(db, storage=storage).submit_application(
        doctor_user=current_user,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Doctor verification application submitted.",
        data=data,
    )


@router.get(
    "/me",
    response_model=ApiResponse[DoctorVerificationMeData],
    summary="Get authenticated doctor's verification status and current application",
)
def get_my_verification_status(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[DoctorVerificationMeData]:
    data = VerificationService(db, storage=storage).get_doctor_current_status(current_user)
    return ApiResponse(
        success=True,
        message="Doctor verification status retrieved.",
        data=data,
    )


@router.get(
    "/me/documents",
    response_model=ApiResponse[list[VerificationDocumentResponse]],
    summary="List verification documents for the authenticated doctor's active application",
)
def list_my_verification_documents(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[list[VerificationDocumentResponse]]:
    data = VerificationService(db, storage=storage).list_doctor_documents(current_user)
    return ApiResponse(
        success=True,
        message="Verification documents retrieved.",
        data=data,
    )


@router.post(
    "/me/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[VerificationDocumentResponse],
    summary="Upload a private verification document (PDF, JPG, JPEG, PNG <= 5 MB)",
)
async def upload_my_verification_document(
    document_type: VerificationDocumentType = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationDocumentResponse]:
    data = await VerificationService(db, storage=storage).upload_document(
        doctor_user=current_user,
        document_type=document_type,
        upload=file,
    )
    return ApiResponse(
        success=True,
        message="Verification document uploaded securely.",
        data=data,
    )


@router.get(
    "/me/documents/{document_id}/url",
    response_model=ApiResponse[VerificationDocumentSignedUrlResponse],
    summary="Generate short-lived signed URL for an owned verification document",
)
def get_my_verification_document_url(
    document_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationDocumentSignedUrlResponse]:
    data = VerificationService(db, storage=storage).get_document_signed_url(
        requester=current_user,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Signed document URL generated.",
        data=data,
    )


@router.get(
    "/me/history",
    response_model=ApiResponse[DoctorVerificationHistoryData],
    summary="Get full verification application history for the authenticated doctor",
)
def get_my_verification_history(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[DoctorVerificationHistoryData]:
    data = VerificationService(db, storage=storage).get_doctor_history(current_user)
    return ApiResponse(
        success=True,
        message="Doctor verification history retrieved.",
        data=data,
    )
