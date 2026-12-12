from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_doctor, require_patient
from app.core.database import get_db
from app.models.clinical_diagnostics import FundusImageType
from app.models.consent import ConsentScope
from app.models.medical_record import AffectedEye
from app.models.user import User
from app.schemas.clinical_diagnostics import (
    FundusImageListData,
    FundusImageResponse,
    FundusNotesUpdateRequest,
    ScopedConsentedPatientListData,
    SignedClinicalFileUrlData,
)
from app.schemas.system import ApiResponse
from app.services.clinical_diagnostics_service import (
    ClinicalDiagnosticsService,
    get_fundus_storage_service,
)
from app.services.storage_service import SupabaseStorageService

router = APIRouter(prefix="/fundus", tags=["Fundus Imaging"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[FundusImageResponse],
    summary="Upload a private fundus image (patient own account or consented verified doctor)",
)
async def upload_fundus_image(
    file: UploadFile = File(...),
    eye_side: AffectedEye = Form(...),
    image_type: FundusImageType = Form(...),
    patient_user_id: Optional[UUID] = Form(default=None),
    encounter_id: Optional[UUID] = Form(default=None),
    captured_at: Optional[datetime] = Form(default=None),
    image_description: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    fundus_storage: SupabaseStorageService = Depends(get_fundus_storage_service),
) -> ApiResponse[FundusImageResponse]:
    data = await ClinicalDiagnosticsService(
        db, fundus_storage=fundus_storage
    ).upload_fundus_image(
        current_user=current_user,
        file=file,
        eye_side=eye_side,
        image_type=image_type,
        patient_user_id=patient_user_id,
        encounter_id=encounter_id,
        captured_at=captured_at,
        image_description=image_description,
    )
    return ApiResponse(
        success=True,
        message="Fundus image uploaded successfully.",
        data=data,
    )


@router.get(
    "/patient/me",
    response_model=ApiResponse[FundusImageListData],
    summary="List fundus images belonging to the authenticated patient",
)
def list_my_fundus_images(
    eye_side: Optional[AffectedEye] = Query(default=None),
    include_archived: bool = Query(default=False),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[FundusImageListData]:
    data = ClinicalDiagnosticsService(db).list_patient_fundus_images(
        patient_user=current_user,
        eye_side=eye_side,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="Patient fundus images retrieved.",
        data=data,
    )


@router.get(
    "/patient/me/{image_id}",
    response_model=ApiResponse[FundusImageResponse],
    summary="Get metadata for a fundus image belonging to the authenticated patient",
)
def get_my_fundus_image(
    image_id: UUID,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[FundusImageResponse]:
    data = ClinicalDiagnosticsService(db).get_patient_fundus_image_detail(
        patient_user=current_user,
        image_id=image_id,
    )
    return ApiResponse(
        success=True,
        message="Fundus image details retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients",
    response_model=ApiResponse[ScopedConsentedPatientListData],
    summary="List patients who have granted FUNDUS_IMAGES consent to the verified doctor",
)
def list_fundus_authorized_patients(
    search: Optional[str] = Query(default=None, max_length=150),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[ScopedConsentedPatientListData]:
    data = ClinicalDiagnosticsService(db).list_scoped_patients_for_doctor(
        doctor_user=current_user,
        required_scope=ConsentScope.FUNDUS_IMAGES,
        resource_type="fundus_image",
        search=search,
    )
    return ApiResponse(
        success=True,
        message="Fundus-authorized patients retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients/{patient_user_id}",
    response_model=ApiResponse[FundusImageListData],
    summary="List fundus images for a consented patient",
)
def list_doctor_patient_fundus_images(
    patient_user_id: UUID,
    eye_side: Optional[AffectedEye] = Query(default=None),
    include_archived: bool = Query(default=False),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[FundusImageListData]:
    data = ClinicalDiagnosticsService(db).list_doctor_patient_fundus_images(
        doctor_user=current_user,
        patient_user_id=patient_user_id,
        eye_side=eye_side,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="Patient fundus images retrieved.",
        data=data,
    )


@router.get(
    "/{image_id}/url",
    response_model=ApiResponse[SignedClinicalFileUrlData],
    summary="Generate a short-lived signed URL for an authorized fundus image",
)
def get_fundus_signed_url(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    fundus_storage: SupabaseStorageService = Depends(get_fundus_storage_service),
) -> ApiResponse[SignedClinicalFileUrlData]:
    data = ClinicalDiagnosticsService(
        db, fundus_storage=fundus_storage
    ).get_fundus_signed_url(
        current_user=current_user,
        image_id=image_id,
    )
    return ApiResponse(
        success=True,
        message="Signed fundus image URL generated.",
        data=data,
    )


@router.patch(
    "/{image_id}/notes",
    response_model=ApiResponse[FundusImageResponse],
    summary="Add or update clinician review notes on a fundus image",
)
def update_fundus_clinician_notes(
    image_id: UUID,
    payload: FundusNotesUpdateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[FundusImageResponse]:
    data = ClinicalDiagnosticsService(db).update_fundus_clinician_notes(
        doctor_user=current_user,
        image_id=image_id,
        clinician_notes=payload.clinician_notes,
    )
    return ApiResponse(
        success=True,
        message="Clinician review notes saved.",
        data=data,
    )


@router.post(
    "/{image_id}/archive",
    response_model=ApiResponse[FundusImageResponse],
    summary="Archive a fundus image (owner patient or consented verified doctor)",
)
def archive_fundus_image(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[FundusImageResponse]:
    data = ClinicalDiagnosticsService(db).archive_fundus_image(
        current_user=current_user,
        image_id=image_id,
    )
    return ApiResponse(
        success=True,
        message="Fundus image archived.",
        data=data,
    )
