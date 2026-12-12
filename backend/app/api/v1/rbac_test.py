from fastapi import APIRouter, Depends

from app.api.deps import require_admin, require_doctor, require_patient
from app.models.user import User
from app.schemas.auth import RoleAccessTestData
from app.schemas.system import ApiResponse

router = APIRouter(tags=["RBAC Verification"])


@router.get(
    "/patient/test-access",
    response_model=ApiResponse[RoleAccessTestData],
    summary="Phase 2 RBAC verification endpoint for patient role",
)
def patient_test_access(
    current_user: User = Depends(require_patient),
) -> ApiResponse[RoleAccessTestData]:
    return ApiResponse(
        success=True,
        message="Patient access verified.",
        data=RoleAccessTestData(
            user_id=current_user.id,
            email=current_user.email,
            role=current_user.role,
            account_status=current_user.account_status,
            access_scope="patient",
        ),
    )


@router.get(
    "/doctor/test-access",
    response_model=ApiResponse[RoleAccessTestData],
    summary="Phase 2 RBAC verification endpoint for doctor role",
)
def doctor_test_access(
    current_user: User = Depends(require_doctor),
) -> ApiResponse[RoleAccessTestData]:
    verification_status = (
        current_user.doctor_auth_profile.verification_status
        if current_user.doctor_auth_profile is not None
        else None
    )
    return ApiResponse(
        success=True,
        message="Doctor access verified.",
        data=RoleAccessTestData(
            user_id=current_user.id,
            email=current_user.email,
            role=current_user.role,
            account_status=current_user.account_status,
            verification_status=verification_status,
            access_scope="doctor",
        ),
    )


@router.get(
    "/admin/test-access",
    response_model=ApiResponse[RoleAccessTestData],
    summary="Phase 2 RBAC verification endpoint for admin role",
)
def admin_test_access(
    current_user: User = Depends(require_admin),
) -> ApiResponse[RoleAccessTestData]:
    return ApiResponse(
        success=True,
        message="Administrator access verified.",
        data=RoleAccessTestData(
            user_id=current_user.id,
            email=current_user.email,
            role=current_user.role,
            account_status=current_user.account_status,
            access_scope="admin",
        ),
    )
