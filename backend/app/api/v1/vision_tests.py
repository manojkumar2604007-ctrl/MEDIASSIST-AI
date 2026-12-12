from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_doctor, require_patient
from app.core.database import get_db
from app.models.consent import ConsentScope
from app.models.user import User
from app.schemas.clinical_diagnostics import (
    ScopedConsentedPatientListData,
    VisionTestCreateRequest,
    VisionTestListData,
    VisionTestResponse,
    VisionTestUpdateRequest,
)
from app.schemas.system import ApiResponse
from app.services.clinical_diagnostics_service import ClinicalDiagnosticsService

router = APIRouter(prefix="/vision-tests", tags=["Vision Tests"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[VisionTestResponse],
    summary="Record a new visual acuity / vision test for a consented patient",
)
def create_vision_test(
    payload: VisionTestCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestResponse]:
    data = ClinicalDiagnosticsService(db).create_vision_test(
        doctor_user=current_user,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Vision test recorded.",
        data=data,
    )


@router.get(
    "/patient/me",
    response_model=ApiResponse[VisionTestListData],
    summary="List vision test records belonging to the authenticated patient",
)
def list_my_vision_tests(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestListData]:
    data = ClinicalDiagnosticsService(db).list_patient_vision_tests(
        patient_user=current_user,
        chronological_asc=False,
    )
    return ApiResponse(
        success=True,
        message="Vision tests retrieved.",
        data=data,
    )


@router.get(
    "/patient/me/history",
    response_model=ApiResponse[VisionTestListData],
    summary="Get chronological vision test comparison history for the authenticated patient",
)
def get_my_vision_test_history(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestListData]:
    data = ClinicalDiagnosticsService(db).list_patient_vision_tests(
        patient_user=current_user,
        chronological_asc=True,
    )
    return ApiResponse(
        success=True,
        message="Chronological vision test history retrieved.",
        data=data,
    )


@router.get(
    "/patient/me/{test_id}",
    response_model=ApiResponse[VisionTestResponse],
    summary="Get details for a specific vision test belonging to the authenticated patient",
)
def get_my_vision_test_detail(
    test_id: UUID,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestResponse]:
    data = ClinicalDiagnosticsService(db).get_patient_vision_test_detail(
        patient_user=current_user,
        test_id=test_id,
    )
    return ApiResponse(
        success=True,
        message="Vision test details retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients",
    response_model=ApiResponse[ScopedConsentedPatientListData],
    summary="List patients who have granted VISION_TESTS consent to the verified doctor",
)
def list_vision_test_authorized_patients(
    search: Optional[str] = Query(default=None, max_length=150),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[ScopedConsentedPatientListData]:
    data = ClinicalDiagnosticsService(db).list_scoped_patients_for_doctor(
        doctor_user=current_user,
        required_scope=ConsentScope.VISION_TESTS,
        resource_type="vision_test",
        search=search,
    )
    return ApiResponse(
        success=True,
        message="Vision-test-authorized patients retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients/{patient_user_id}",
    response_model=ApiResponse[VisionTestListData],
    summary="List vision test history for a consented patient",
)
def list_doctor_patient_vision_tests(
    patient_user_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestListData]:
    data = ClinicalDiagnosticsService(db).list_doctor_patient_vision_tests(
        doctor_user=current_user,
        patient_user_id=patient_user_id,
    )
    return ApiResponse(
        success=True,
        message="Patient vision tests retrieved.",
        data=data,
    )


@router.patch(
    "/{test_id}",
    response_model=ApiResponse[VisionTestResponse],
    summary="Update a draft vision test record (authoring clinician only)",
)
def update_vision_test(
    test_id: UUID,
    payload: VisionTestUpdateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestResponse]:
    data = ClinicalDiagnosticsService(db).update_vision_test(
        doctor_user=current_user,
        test_id=test_id,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Vision test updated.",
        data=data,
    )


@router.post(
    "/{test_id}/finalize",
    response_model=ApiResponse[VisionTestResponse],
    summary="Finalize a draft vision test record (authoring clinician only)",
)
def finalize_vision_test(
    test_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[VisionTestResponse]:
    data = ClinicalDiagnosticsService(db).finalize_vision_test(
        doctor_user=current_user,
        test_id=test_id,
    )
    return ApiResponse(
        success=True,
        message="Vision test finalized.",
        data=data,
    )
