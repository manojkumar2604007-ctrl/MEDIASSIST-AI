from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.audit_log import AuditEventType
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.user import User, UserRole
from app.schemas.admin import AdminUserDetailData, AdminUserListData
from app.schemas.audit import AuditLogListData
from app.schemas.system import ApiResponse
from app.schemas.verification import (
    AdminApproveRequest,
    AdminDecisionReasonRequest,
    AdminVerificationDetailData,
    AdminVerificationListData,
    VerificationApplicationResponse,
    VerificationDocumentSignedUrlResponse,
)
from app.services.admin_service import AdminService
from app.services.audit_service import AuditService
from app.services.storage_service import SupabaseStorageService
from app.services.verification_service import (
    VerificationService,
    get_verification_storage_service,
)

router = APIRouter(prefix="/admin", tags=["Admin Management"])


@router.get(
    "/users",
    response_model=ApiResponse[AdminUserListData],
    summary="Search and list users with Phase 3 profile summaries",
)
def list_admin_users(
    search: Optional[str] = Query(default=None, max_length=150),
    role: Optional[UserRole] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[AdminUserListData]:
    data = AdminService(db).list_users(
        search=search,
        role=role.value if role is not None else None,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Users retrieved successfully.",
        data=data,
    )


@router.get(
    "/users/{user_id}",
    response_model=ApiResponse[AdminUserDetailData],
    summary="Get account and profile summary for a specific user",
)
def get_admin_user_detail(
    user_id: UUID,
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[AdminUserDetailData]:
    data = AdminService(db).get_user_detail(user_id)
    return ApiResponse(
        success=True,
        message="User profile summary retrieved successfully.",
        data=data,
    )


@router.get(
    "/verifications/doctors",
    response_model=ApiResponse[AdminVerificationListData],
    summary="List and filter doctor verification applications",
)
def list_doctor_verifications(
    status: Optional[DoctorVerificationStatus] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[AdminVerificationListData]:
    data = VerificationService(db, storage=storage).list_applications_for_admin(
        status_filter=status.value if status is not None else None,
        search=search,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Doctor verification applications retrieved.",
        data=data,
    )


@router.get(
    "/verifications/doctors/{application_id}",
    response_model=ApiResponse[AdminVerificationDetailData],
    summary="Get full doctor verification application details, documents, and history",
)
def get_doctor_verification_detail(
    application_id: UUID,
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[AdminVerificationDetailData]:
    data = VerificationService(db, storage=storage).get_application_detail_for_admin(
        application_id
    )
    return ApiResponse(
        success=True,
        message="Doctor verification application details retrieved.",
        data=data,
    )


@router.get(
    "/verifications/doctors/{application_id}/documents/{document_id}/url",
    response_model=ApiResponse[VerificationDocumentSignedUrlResponse],
    summary="Generate short-lived signed URL for admin document preview",
)
def get_admin_verification_document_url(
    application_id: UUID,
    document_id: UUID,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationDocumentSignedUrlResponse]:
    data = VerificationService(db, storage=storage).get_document_signed_url(
        requester=admin_user,
        document_id=document_id,
        application_id=application_id,
    )
    return ApiResponse(
        success=True,
        message="Signed verification document URL generated.",
        data=data,
    )


@router.post(
    "/verifications/doctors/{application_id}/review",
    response_model=ApiResponse[VerificationApplicationResponse],
    summary="Move a pending doctor verification application to under_review",
)
def start_doctor_verification_review(
    application_id: UUID,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationApplicationResponse]:
    data = VerificationService(db, storage=storage).start_review(
        application_id=application_id,
        admin_user=admin_user,
    )
    return ApiResponse(
        success=True,
        message="Verification application marked as under review.",
        data=data,
    )


@router.post(
    "/verifications/doctors/{application_id}/approve",
    response_model=ApiResponse[VerificationApplicationResponse],
    summary="Approve a doctor verification application",
)
def approve_doctor_verification(
    application_id: UUID,
    payload: Optional[AdminApproveRequest] = Body(default=None),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationApplicationResponse]:
    data = VerificationService(db, storage=storage).approve_application(
        application_id=application_id,
        admin_user=admin_user,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Doctor verification application approved.",
        data=data,
    )


@router.post(
    "/verifications/doctors/{application_id}/reject",
    response_model=ApiResponse[VerificationApplicationResponse],
    summary="Reject a doctor verification application with a required reason",
)
def reject_doctor_verification(
    application_id: UUID,
    payload: AdminDecisionReasonRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationApplicationResponse]:
    data = VerificationService(db, storage=storage).reject_application(
        application_id=application_id,
        admin_user=admin_user,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Doctor verification application rejected.",
        data=data,
    )


@router.post(
    "/verifications/doctors/{application_id}/request-resubmission",
    response_model=ApiResponse[VerificationApplicationResponse],
    summary="Request document resubmission for a doctor verification application",
)
def request_doctor_verification_resubmission(
    application_id: UUID,
    payload: AdminDecisionReasonRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_verification_storage_service),
) -> ApiResponse[VerificationApplicationResponse]:
    data = VerificationService(db, storage=storage).request_resubmission(
        application_id=application_id,
        admin_user=admin_user,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Resubmission requested from doctor.",
        data=data,
    )


@router.get(
    "/audit-logs",
    response_model=ApiResponse[AuditLogListData],
    summary="View append-only verification and consent audit logs",
)
def list_audit_logs(
    event_type: Optional[AuditEventType] = Query(default=None),
    resource_type: Optional[str] = Query(default=None, max_length=64),
    actor_user_id: Optional[UUID] = Query(default=None),
    target_user_id: Optional[UUID] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[AuditLogListData]:
    data = AuditService(db).list_audit_logs(
        event_type=event_type.value if event_type is not None else None,
        resource_type=resource_type,
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Audit logs retrieved.",
        data=data,
    )
