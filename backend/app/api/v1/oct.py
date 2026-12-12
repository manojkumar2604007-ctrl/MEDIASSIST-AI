from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_doctor, require_patient
from app.core.database import get_db
from app.models.clinical_diagnostics import OctScanType
from app.models.consent import ConsentScope
from app.models.medical_record import AffectedEye
from app.models.user import User
from app.schemas.clinical_diagnostics import (
    OctObservationsUpdateRequest,
    OctRecordListData,
    OctRecordResponse,
    ScopedConsentedPatientListData,
    SignedClinicalFileUrlData,
)
from app.schemas.system import ApiResponse
from app.services.clinical_diagnostics_service import (
    ClinicalDiagnosticsService,
    get_oct_storage_service,
)
from app.services.storage_service import SupabaseStorageService

router = APIRouter(prefix="/oct", tags=["OCT Management"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[OctRecordResponse],
    summary="Upload a private OCT scan image and optional PDF report",
)
async def upload_oct_record(
    scan_file: UploadFile = File(...),
    eye_side: AffectedEye = Form(...),
    scan_type: OctScanType = Form(...),
    scan_date: date = Form(...),
    patient_user_id: Optional[UUID] = Form(default=None),
    encounter_id: Optional[UUID] = Form(default=None),
    device_manufacturer: Optional[str] = Form(default=None),
    device_model: Optional[str] = Form(default=None),
    report_file: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    oct_storage: SupabaseStorageService = Depends(get_oct_storage_service),
) -> ApiResponse[OctRecordResponse]:
    data = await ClinicalDiagnosticsService(
        db, oct_storage=oct_storage
    ).upload_oct_record(
        current_user=current_user,
        scan_file=scan_file,
        eye_side=eye_side,
        scan_type=scan_type,
        scan_date=scan_date,
        patient_user_id=patient_user_id,
        encounter_id=encounter_id,
        device_manufacturer=device_manufacturer,
        device_model=device_model,
        report_file=report_file,
    )
    return ApiResponse(
        success=True,
        message="OCT record uploaded successfully.",
        data=data,
    )


@router.get(
    "/patient/me",
    response_model=ApiResponse[OctRecordListData],
    summary="List OCT records belonging to the authenticated patient",
)
def list_my_oct_records(
    eye_side: Optional[AffectedEye] = Query(default=None),
    include_archived: bool = Query(default=False),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[OctRecordListData]:
    data = ClinicalDiagnosticsService(db).list_patient_oct_records(
        patient_user=current_user,
        eye_side=eye_side,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="Patient OCT records retrieved.",
        data=data,
    )


@router.get(
    "/patient/me/{record_id}",
    response_model=ApiResponse[OctRecordResponse],
    summary="Get metadata for an OCT record belonging to the authenticated patient",
)
def get_my_oct_record(
    record_id: UUID,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[OctRecordResponse]:
    data = ClinicalDiagnosticsService(db).get_patient_oct_record_detail(
        patient_user=current_user,
        record_id=record_id,
    )
    return ApiResponse(
        success=True,
        message="OCT record details retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients",
    response_model=ApiResponse[ScopedConsentedPatientListData],
    summary="List patients who have granted OCT_REPORTS consent to the verified doctor",
)
def list_oct_authorized_patients(
    search: Optional[str] = Query(default=None, max_length=150),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[ScopedConsentedPatientListData]:
    data = ClinicalDiagnosticsService(db).list_scoped_patients_for_doctor(
        doctor_user=current_user,
        required_scope=ConsentScope.OCT_REPORTS,
        resource_type="oct_record",
        search=search,
    )
    return ApiResponse(
        success=True,
        message="OCT-authorized patients retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients/{patient_user_id}",
    response_model=ApiResponse[OctRecordListData],
    summary="List OCT records for a consented patient",
)
def list_doctor_patient_oct_records(
    patient_user_id: UUID,
    eye_side: Optional[AffectedEye] = Query(default=None),
    include_archived: bool = Query(default=False),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[OctRecordListData]:
    data = ClinicalDiagnosticsService(db).list_doctor_patient_oct_records(
        doctor_user=current_user,
        patient_user_id=patient_user_id,
        eye_side=eye_side,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="Patient OCT records retrieved.",
        data=data,
    )


@router.get(
    "/{record_id}/scan-url",
    response_model=ApiResponse[SignedClinicalFileUrlData],
    summary="Generate a short-lived signed URL for an authorized OCT scan image",
)
def get_oct_scan_signed_url(
    record_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    oct_storage: SupabaseStorageService = Depends(get_oct_storage_service),
) -> ApiResponse[SignedClinicalFileUrlData]:
    data = ClinicalDiagnosticsService(
        db, oct_storage=oct_storage
    ).get_oct_scan_signed_url(
        current_user=current_user,
        record_id=record_id,
    )
    return ApiResponse(
        success=True,
        message="Signed OCT scan URL generated.",
        data=data,
    )


@router.get(
    "/{record_id}/report-url",
    response_model=ApiResponse[SignedClinicalFileUrlData],
    summary="Generate a short-lived signed URL for an authorized OCT PDF report",
)
def get_oct_report_signed_url(
    record_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    oct_storage: SupabaseStorageService = Depends(get_oct_storage_service),
) -> ApiResponse[SignedClinicalFileUrlData]:
    data = ClinicalDiagnosticsService(
        db, oct_storage=oct_storage
    ).get_oct_report_signed_url(
        current_user=current_user,
        record_id=record_id,
    )
    return ApiResponse(
        success=True,
        message="Signed OCT report URL generated.",
        data=data,
    )


@router.patch(
    "/{record_id}/observations",
    response_model=ApiResponse[OctRecordResponse],
    summary="Add or update clinician observations on an OCT record",
)
def update_oct_observations(
    record_id: UUID,
    payload: OctObservationsUpdateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[OctRecordResponse]:
    data = ClinicalDiagnosticsService(db).update_oct_observations(
        doctor_user=current_user,
        record_id=record_id,
        clinician_observations=payload.clinician_observations,
    )
    return ApiResponse(
        success=True,
        message="Clinician OCT observations saved.",
        data=data,
    )


@router.post(
    "/{record_id}/archive",
    response_model=ApiResponse[OctRecordResponse],
    summary="Archive an OCT record (owner patient or consented verified doctor)",
)
def archive_oct_record(
    record_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[OctRecordResponse]:
    data = ClinicalDiagnosticsService(db).archive_oct_record(
        current_user=current_user,
        record_id=record_id,
    )
    return ApiResponse(
        success=True,
        message="OCT record archived.",
        data=data,
    )
