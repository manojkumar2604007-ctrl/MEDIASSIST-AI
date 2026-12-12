from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_doctor, require_patient
from app.core.database import get_db
from app.models.user import User
from app.schemas.medical_record import (
    AuthorizedPatientListData,
    DiagnosisListData,
    DoctorPatientRecordOverviewData,
    EncounterAmendRequest,
    EncounterCreateRequest,
    EncounterDetailResponse,
    EncounterFinalizeRequest,
    EncounterListData,
    EncounterUpdateRequest,
    ExaminationListData,
    EyeDiagnosisCreateRequest,
    EyeDiagnosisResponse,
    EyeExaminationCreateRequest,
    EyeExaminationResponse,
    EyeMedicalRecordVersionListData,
    PatientEyeMedicalHistoryResponse,
    PatientEyeMedicalHistoryUpsertRequest,
    PatientTimelineData,
)
from app.schemas.system import ApiResponse
from app.services.medical_record_service import MedicalRecordService

router = APIRouter(prefix="/medical-records", tags=["Eye Medical Records"])


# ------------------------------------------------------------------
# Patient Eye Medical History
# ------------------------------------------------------------------
@router.post(
    "/patient/history",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PatientEyeMedicalHistoryResponse],
    summary="Create self-reported patient eye medical history",
)
def create_patient_history(
    payload: PatientEyeMedicalHistoryUpsertRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientEyeMedicalHistoryResponse]:
    data = MedicalRecordService(db).create_patient_history(
        patient_user=current_user, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Patient eye medical history created.",
        data=data,
    )


@router.get(
    "/patient/history",
    response_model=ApiResponse[PatientEyeMedicalHistoryResponse],
    summary="Get authenticated patient's eye medical history",
)
def get_patient_history(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientEyeMedicalHistoryResponse]:
    data = MedicalRecordService(db).get_patient_history(patient_user=current_user)
    return ApiResponse(
        success=True,
        message="Patient eye medical history retrieved.",
        data=data,
    )


@router.patch(
    "/patient/history",
    response_model=ApiResponse[PatientEyeMedicalHistoryResponse],
    summary="Update authenticated patient's self-reported eye medical history",
)
def update_patient_history(
    payload: PatientEyeMedicalHistoryUpsertRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientEyeMedicalHistoryResponse]:
    data = MedicalRecordService(db).update_patient_history(
        patient_user=current_user, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Patient eye medical history updated.",
        data=data,
    )


# ------------------------------------------------------------------
# Patient Medical Encounters & Timeline
# ------------------------------------------------------------------
@router.get(
    "/patient/encounters",
    response_model=ApiResponse[EncounterListData],
    summary="List authenticated patient's eye medical encounters",
)
def list_patient_encounters(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterListData]:
    data = MedicalRecordService(db).list_patient_encounters(patient_user=current_user)
    return ApiResponse(
        success=True,
        message="Patient medical encounters retrieved.",
        data=data,
    )


@router.get(
    "/patient/encounters/{encounter_id}",
    response_model=ApiResponse[EncounterDetailResponse],
    summary="Get full encounter details for authenticated patient",
)
def get_patient_encounter_detail(
    encounter_id: UUID,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterDetailResponse]:
    data = MedicalRecordService(db).get_patient_encounter_detail(
        patient_user=current_user, encounter_id=encounter_id
    )
    return ApiResponse(
        success=True,
        message="Medical encounter details retrieved.",
        data=data,
    )


@router.get(
    "/patient/timeline",
    response_model=ApiResponse[PatientTimelineData],
    summary="Get chronological consultation timeline for authenticated patient",
)
def get_patient_timeline(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientTimelineData]:
    data = MedicalRecordService(db).get_patient_timeline(patient_user=current_user)
    return ApiResponse(
        success=True,
        message="Patient medical record timeline retrieved.",
        data=data,
    )


# ------------------------------------------------------------------
# Doctor Consented Patient Views & Clinical Encounters
# ------------------------------------------------------------------
@router.get(
    "/doctor/patients",
    response_model=ApiResponse[AuthorizedPatientListData],
    summary="List patients who have granted EYE_MEDICAL_RECORDS consent to the verified doctor",
)
def list_authorized_patients(
    search: Optional[str] = Query(default=None, max_length=150),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[AuthorizedPatientListData]:
    data = MedicalRecordService(db).list_authorized_patients_for_doctor(
        doctor_user=current_user, search=search
    )
    return ApiResponse(
        success=True,
        message="Authorized patients retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients/{patient_user_id}",
    response_model=ApiResponse[DoctorPatientRecordOverviewData],
    summary="View patient-reported history and encounter list for a consented patient",
)
def get_doctor_patient_record_overview(
    patient_user_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DoctorPatientRecordOverviewData]:
    data = MedicalRecordService(db).get_doctor_patient_record_overview(
        doctor_user=current_user, patient_user_id=patient_user_id
    )
    return ApiResponse(
        success=True,
        message="Patient medical record overview retrieved.",
        data=data,
    )


@router.post(
    "/doctor/encounters",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[EncounterDetailResponse],
    summary="Create a draft clinical eye-care encounter for a consented patient",
)
def create_encounter(
    payload: EncounterCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterDetailResponse]:
    data = MedicalRecordService(db).create_encounter(
        doctor_user=current_user, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Draft clinical encounter created.",
        data=data,
    )


@router.get(
    "/doctor/encounters/{encounter_id}",
    response_model=ApiResponse[EncounterDetailResponse],
    summary="Get full encounter details for a consented patient",
)
def get_doctor_encounter_detail(
    encounter_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterDetailResponse]:
    data = MedicalRecordService(db).get_doctor_encounter_detail(
        doctor_user=current_user, encounter_id=encounter_id
    )
    return ApiResponse(
        success=True,
        message="Clinical encounter details retrieved.",
        data=data,
    )


@router.patch(
    "/doctor/encounters/{encounter_id}",
    response_model=ApiResponse[EncounterDetailResponse],
    summary="Update a draft clinical encounter",
)
def update_draft_encounter(
    encounter_id: UUID,
    payload: EncounterUpdateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterDetailResponse]:
    data = MedicalRecordService(db).update_draft_encounter(
        doctor_user=current_user, encounter_id=encounter_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Draft clinical encounter updated.",
        data=data,
    )


@router.post(
    "/doctor/encounters/{encounter_id}/finalize",
    response_model=ApiResponse[EncounterDetailResponse],
    summary="Finalize a draft encounter and capture version 1 snapshot",
)
def finalize_encounter(
    encounter_id: UUID,
    payload: Optional[EncounterFinalizeRequest] = Body(default=None),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterDetailResponse]:
    data = MedicalRecordService(db).finalize_encounter(
        doctor_user=current_user, encounter_id=encounter_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Clinical encounter finalized.",
        data=data,
    )


@router.post(
    "/doctor/encounters/{encounter_id}/amend",
    response_model=ApiResponse[EncounterDetailResponse],
    summary="Amend a finalized encounter with mandatory reason and preserve version history",
)
def amend_encounter(
    encounter_id: UUID,
    payload: EncounterAmendRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EncounterDetailResponse]:
    data = MedicalRecordService(db).amend_encounter(
        doctor_user=current_user, encounter_id=encounter_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Clinical encounter amended and version archived.",
        data=data,
    )


# ------------------------------------------------------------------
# Eye Examinations, Diagnoses & Record Versions
# ------------------------------------------------------------------
@router.post(
    "/doctor/encounters/{encounter_id}/examination",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[EyeExaminationResponse],
    summary="Record eye examination measurements and findings on a draft encounter",
)
def create_examination(
    encounter_id: UUID,
    payload: EyeExaminationCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EyeExaminationResponse]:
    data = MedicalRecordService(db).create_examination(
        doctor_user=current_user, encounter_id=encounter_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Eye examination recorded.",
        data=data,
    )


@router.get(
    "/encounters/{encounter_id}/examination",
    response_model=ApiResponse[ExaminationListData],
    summary="Get eye examination records for an authorized encounter",
)
def list_encounter_examinations(
    encounter_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ExaminationListData]:
    data = MedicalRecordService(db).list_encounter_examinations(
        current_user=current_user, encounter_id=encounter_id
    )
    return ApiResponse(
        success=True,
        message="Eye examination records retrieved.",
        data=data,
    )


@router.post(
    "/doctor/encounters/{encounter_id}/diagnoses",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[EyeDiagnosisResponse],
    summary="Record clinician-authored eye diagnosis on a draft encounter",
)
def create_diagnosis(
    encounter_id: UUID,
    payload: EyeDiagnosisCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[EyeDiagnosisResponse]:
    data = MedicalRecordService(db).create_diagnosis(
        doctor_user=current_user, encounter_id=encounter_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Eye diagnosis recorded.",
        data=data,
    )


@router.get(
    "/encounters/{encounter_id}/diagnoses",
    response_model=ApiResponse[DiagnosisListData],
    summary="Get clinician diagnoses for an authorized encounter",
)
def list_encounter_diagnoses(
    encounter_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DiagnosisListData]:
    data = MedicalRecordService(db).list_encounter_diagnoses(
        current_user=current_user, encounter_id=encounter_id
    )
    return ApiResponse(
        success=True,
        message="Eye diagnoses retrieved.",
        data=data,
    )


@router.get(
    "/encounters/{encounter_id}/versions",
    response_model=ApiResponse[EyeMedicalRecordVersionListData],
    summary="Get read-only version snapshot history for an authorized encounter",
)
def list_encounter_versions(
    encounter_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[EyeMedicalRecordVersionListData]:
    data = MedicalRecordService(db).list_encounter_versions(
        current_user=current_user, encounter_id=encounter_id
    )
    return ApiResponse(
        success=True,
        message="Encounter version history retrieved.",
        data=data,
    )
