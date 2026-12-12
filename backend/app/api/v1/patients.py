from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_patient
from app.core.database import get_db
from app.models.user import User
from app.schemas.patient import (
    PatientProfileResponse,
    PatientProfileUpsertRequest,
    ProfileCompletionSummary,
)
from app.schemas.system import ApiResponse
from app.services.patient_service import PatientService

router = APIRouter(prefix="/patients", tags=["Patient Profiles"])


@router.get(
    "/me",
    response_model=ApiResponse[PatientProfileResponse],
    summary="Get authenticated patient's profile",
)
def get_my_patient_profile(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientProfileResponse]:
    data = PatientService(db).get_my_profile(current_user)
    return ApiResponse(
        success=True,
        message="Patient profile retrieved successfully.",
        data=data,
    )


@router.get(
    "/me/completion",
    response_model=ApiResponse[ProfileCompletionSummary],
    summary="Get authenticated patient's profile completion summary",
)
def get_my_patient_completion(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[ProfileCompletionSummary]:
    data = PatientService(db).get_my_completion(current_user)
    return ApiResponse(
        success=True,
        message="Patient profile completion calculated.",
        data=data,
    )


@router.post(
    "/profile",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PatientProfileResponse],
    summary="Create authenticated patient's profile",
)
def create_patient_profile(
    payload: PatientProfileUpsertRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientProfileResponse]:
    data = PatientService(db).create_my_profile(current_user, payload)
    return ApiResponse(
        success=True,
        message="Patient profile created successfully.",
        data=data,
    )


@router.patch(
    "/me",
    response_model=ApiResponse[PatientProfileResponse],
    summary="Update authenticated patient's profile",
)
def update_my_patient_profile(
    payload: PatientProfileUpsertRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientProfileResponse]:
    data = PatientService(db).update_my_profile(current_user, payload)
    return ApiResponse(
        success=True,
        message="Patient profile updated successfully.",
        data=data,
    )


@router.get(
    "/{patient_id}",
    response_model=ApiResponse[PatientProfileResponse],
    summary="Get a patient profile when requester is owner or admin",
)
def get_patient_profile_by_id(
    patient_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[PatientProfileResponse]:
    data = PatientService(db).get_patient_profile_authorized(
        requester=current_user,
        patient_identifier=patient_id,
    )
    return ApiResponse(
        success=True,
        message="Patient profile retrieved successfully.",
        data=data,
    )
