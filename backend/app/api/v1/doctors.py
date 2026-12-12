from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_doctor
from app.core.database import get_db
from app.models.user import User
from app.schemas.doctor import DoctorProfileResponse, DoctorProfileUpsertRequest
from app.schemas.patient import ProfileCompletionSummary
from app.schemas.system import ApiResponse
from app.services.doctor_service import DoctorService

router = APIRouter(prefix="/doctors", tags=["Doctor Profiles"])


@router.get(
    "/me",
    response_model=ApiResponse[DoctorProfileResponse],
    summary="Get authenticated doctor's profile",
)
def get_my_doctor_profile(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DoctorProfileResponse]:
    data = DoctorService(db).get_my_profile(current_user)
    return ApiResponse(
        success=True,
        message="Doctor profile retrieved successfully.",
        data=data,
    )


@router.get(
    "/me/completion",
    response_model=ApiResponse[ProfileCompletionSummary],
    summary="Get authenticated doctor's profile completion summary",
)
def get_my_doctor_completion(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[ProfileCompletionSummary]:
    data = DoctorService(db).get_my_completion(current_user)
    return ApiResponse(
        success=True,
        message="Doctor profile completion calculated.",
        data=data,
    )


@router.post(
    "/profile",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[DoctorProfileResponse],
    summary="Create authenticated doctor's profile",
)
def create_doctor_profile(
    payload: DoctorProfileUpsertRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DoctorProfileResponse]:
    data = DoctorService(db).create_my_profile(current_user, payload)
    return ApiResponse(
        success=True,
        message="Doctor profile created successfully.",
        data=data,
    )


@router.patch(
    "/me",
    response_model=ApiResponse[DoctorProfileResponse],
    summary="Update authenticated doctor's profile",
)
def update_my_doctor_profile(
    payload: DoctorProfileUpsertRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> ApiResponse[DoctorProfileResponse]:
    data = DoctorService(db).update_my_profile(current_user, payload)
    return ApiResponse(
        success=True,
        message="Doctor profile updated successfully.",
        data=data,
    )


@router.get(
    "/{doctor_id}",
    response_model=ApiResponse[DoctorProfileResponse],
    summary="Get a doctor profile when requester is owner or admin",
)
def get_doctor_profile_by_id(
    doctor_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DoctorProfileResponse]:
    data = DoctorService(db).get_doctor_profile_authorized(
        requester=current_user,
        doctor_identifier=doctor_id,
    )
    return ApiResponse(
        success=True,
        message="Doctor profile retrieved successfully.",
        data=data,
    )
