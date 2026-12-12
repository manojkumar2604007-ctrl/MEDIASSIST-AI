from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_doctor, require_patient
from app.core.database import get_db
from app.models.user import User
from app.schemas.consent import (
    ConsentGrantRequest,
    ConsentRevokeRequest,
    DoctorConsentListData,
    PatientConsentListData,
    PatientConsentResponse,
    VerifiedDoctorDirectoryData,
)
from app.schemas.system import ApiResponse
from app.services.consent_service import ConsentService

router = APIRouter(prefix="/consents", tags=["Patient Consents"])


@router.get(
    "/doctors/directory",
    response_model=ApiResponse[VerifiedDoctorDirectoryData],
    summary="List verified, active doctors available for patient consent selection",
)
def list_verified_doctor_directory(
    search: Optional[str] = Query(default=None, max_length=150),
    specialization: Optional[str] = Query(default=None, max_length=100),
    _patient_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[VerifiedDoctorDirectoryData]:
    data = ConsentService(db).list_verified_doctors_directory(
        search=search,
        specialization=specialization,
    )
    return ApiResponse(
        success=True,
        message="Verified doctors directory retrieved.",
        data=data,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PatientConsentResponse],
    summary="Explicitly grant record-sharing consent to a verified doctor",
)
def grant_patient_consent(
    payload: ConsentGrantRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientConsentResponse]:
    data = ConsentService(db).grant_consent(patient_user=current_user, payload=payload)
    return ApiResponse(
        success=True,
        message="Consent granted successfully.",
        data=data,
    )


@router.get(
    "/me",
    response_model=ApiResponse[PatientConsentListData],
    summary="List active and historical consents granted by the authenticated patient",
)
def list_my_consents(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientConsentListData]:
    data = ConsentService(db).list_my_consents(current_user)
    return ApiResponse(
        success=True,
        message="Patient consents retrieved.",
        data=data,
    )


@router.get(
    "/me/{consent_id}",
    response_model=ApiResponse[PatientConsentResponse],
    summary="Get details of a specific consent belonging to the authenticated patient",
)
def get_my_consent_detail(
    consent_id: UUID,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientConsentResponse]:
    data = ConsentService(db).get_my_consent_detail(
        patient_user=current_user,
        consent_id=consent_id,
    )
    return ApiResponse(
        success=True,
        message="Consent details retrieved.",
        data=data,
    )


@router.post(
    "/me/{consent_id}/revoke",
    response_model=ApiResponse[PatientConsentResponse],
    summary="Revoke an active consent immediately",
)
def revoke_my_consent(
    consent_id: UUID,
    payload: Optional[ConsentRevokeRequest] = Body(default=None),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientConsentResponse]:
    data = ConsentService(db).revoke_consent(
        patient_user=current_user,
        consent_id=consent_id,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Consent revoked immediately.",
        data=data,
    )


@router.get(
    "/doctor/me",
    response_model=ApiResponse[DoctorConsentListData],
    summary="List patient consent relationships granted to the authenticated doctor",
)
def list_doctor_received_consents(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DoctorConsentListData]:
    data = ConsentService(db).list_doctor_consents(current_user)
    return ApiResponse(
        success=True,
        message="Doctor consent relationships retrieved.",
        data=data,
    )
