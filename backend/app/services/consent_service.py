from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.audit_log import AuditEventType
from app.models.consent import ConsentScope, ConsentStatus, PatientConsent
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.user import AccountStatus, User, UserRole
from app.repositories.consent_repository import ConsentRepository
from app.schemas.consent import (
    ConsentAuthorizationResult,
    ConsentGrantRequest,
    ConsentRevokeRequest,
    DoctorConsentListData,
    DoctorConsentViewItem,
    PatientConsentListData,
    PatientConsentResponse,
    VerifiedDoctorDirectoryData,
    VerifiedDoctorDirectoryItem,
)
from app.services.audit_service import AuditService


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_patient_consent_response(consent: PatientConsent) -> PatientConsentResponse:
    doctor = consent.doctor
    doc_profile = doctor.doctor_profile if doctor is not None else None
    return PatientConsentResponse(
        id=consent.id,
        patient_user_id=consent.patient_user_id,
        doctor_user_id=consent.doctor_user_id,
        doctor_name=doctor.full_name if doctor is not None else "Doctor",
        doctor_specialization=doc_profile.specialization if doc_profile is not None else None,
        doctor_clinic_name=doc_profile.clinic_name if doc_profile is not None else None,
        consent_status=consent.consent_status,
        access_scopes=list(consent.access_scopes or []),
        purpose=consent.purpose,
        granted_at=consent.granted_at,
        expires_at=consent.expires_at,
        revoked_at=consent.revoked_at,
        revocation_reason=consent.revocation_reason,
        created_at=consent.created_at,
        updated_at=consent.updated_at,
    )


def _sync_if_expired(
    consent: PatientConsent,
    *,
    audit: AuditService,
    actor_user_id: Optional[UUID],
) -> bool:
    """Transition an active consent to EXPIRED if expires_at has passed. Returns True if expired."""
    if consent.consent_status != ConsentStatus.ACTIVE.value:
        return consent.consent_status == ConsentStatus.EXPIRED.value
    if consent.expires_at is None:
        return False
    now = datetime.now(timezone.utc)
    if _as_utc(consent.expires_at) <= now:
        consent.consent_status = ConsentStatus.EXPIRED.value
        audit.record(
            actor_user_id=actor_user_id,
            target_user_id=consent.doctor_user_id,
            event_type=AuditEventType.CONSENT_EXPIRED,
            resource_type="patient_consent",
            resource_id=str(consent.id),
            metadata={"patient_user_id": str(consent.patient_user_id)},
        )
        return True
    return False


def check_patient_consent(
    db: Session,
    *,
    patient_user_id: UUID,
    doctor_user_id: UUID,
    required_scope: ConsentScope | str,
    record_audit_on_denial: bool = True,
) -> ConsentAuthorizationResult:
    """Reusable authorization check enforcing verified doctor + active, unscoped-expired patient consent."""
    repo = ConsentRepository(db)
    audit = AuditService(db)
    scope_value = (
        required_scope.value
        if isinstance(required_scope, ConsentScope)
        else str(required_scope)
    )

    def _deny(
        reason: str,
        *,
        consent_id: Optional[UUID] = None,
        granted_scopes: Optional[list[str]] = None,
    ) -> ConsentAuthorizationResult:
        if record_audit_on_denial:
            audit.record(
                actor_user_id=doctor_user_id,
                target_user_id=patient_user_id,
                event_type=AuditEventType.UNAUTHORIZED_CONSENT_ACCESS_ATTEMPT,
                resource_type="patient_consent",
                resource_id=str(consent_id) if consent_id else None,
                metadata={"required_scope": scope_value, "reason": reason},
            )
            db.commit()
        return ConsentAuthorizationResult(
            authorized=False,
            reason=reason,
            consent_id=consent_id,
            granted_scopes=granted_scopes or [],
        )

    doctor = repo.get_user_with_auth_profile(doctor_user_id)
    if (
        doctor is None
        or not doctor.is_active
        or doctor.account_status != AccountStatus.ACTIVE.value
    ):
        return _deny("Doctor account is missing or inactive.")

    if doctor.role != UserRole.DOCTOR.value:
        return _deny("Target user is not a doctor account.")

    if (
        doctor.doctor_auth_profile is None
        or doctor.doctor_auth_profile.verification_status != DoctorVerificationStatus.VERIFIED.value
    ):
        return _deny("Doctor account is not verified.")

    patient = repo.get_user_with_auth_profile(patient_user_id)
    if (
        patient is None
        or patient.role != UserRole.PATIENT.value
        or not patient.is_active
        or patient.account_status != AccountStatus.ACTIVE.value
    ):
        return _deny("Patient account is missing or inactive.")

    consent = repo.get_active_for_pair(
        patient_user_id=patient_user_id,
        doctor_user_id=doctor_user_id,
    )
    if consent is None:
        return _deny("No active patient consent exists for this doctor.")

    if _sync_if_expired(consent, audit=audit, actor_user_id=doctor_user_id):
        db.commit()
        return _deny(
            "Patient consent has expired.",
            consent_id=consent.id,
            granted_scopes=list(consent.access_scopes or []),
        )

    if consent.revoked_at is not None or consent.consent_status != ConsentStatus.ACTIVE.value:
        return _deny("Patient consent is not active.", consent_id=consent.id)

    granted = list(consent.access_scopes or [])
    if scope_value not in granted:
        return _deny(
            f"Consent does not include required scope: {scope_value}.",
            consent_id=consent.id,
            granted_scopes=granted,
        )

    return ConsentAuthorizationResult(
        authorized=True,
        reason="Consent verified.",
        consent_id=consent.id,
        granted_scopes=granted,
    )


class ConsentService:
    """Patient-controlled record-sharing consent management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ConsentRepository(db)
        self.audit = AuditService(db)

    def list_verified_doctors_directory(
        self,
        *,
        search: Optional[str] = None,
        specialization: Optional[str] = None,
    ) -> VerifiedDoctorDirectoryData:
        doctors = self.repo.list_verified_doctors_directory(
            search=search,
            specialization=specialization,
        )
        items = []
        for doc_user in doctors:
            prof = doc_user.doctor_profile
            items.append(
                VerifiedDoctorDirectoryItem(
                    doctor_user_id=doc_user.id,
                    full_name=doc_user.full_name,
                    professional_title=prof.professional_title if prof else None,
                    specialization=prof.specialization if prof else None,
                    sub_specialization=prof.sub_specialization if prof else None,
                    qualification=prof.qualification if prof else None,
                    experience_years=prof.experience_years if prof else None,
                    clinic_name=prof.clinic_name if prof else None,
                    consultation_mode=prof.consultation_mode if prof else None,
                    languages_spoken=prof.languages_spoken if prof else None,
                    verification_status=DoctorVerificationStatus.VERIFIED.value,
                )
            )
        return VerifiedDoctorDirectoryData(doctors=items)

    def grant_consent(
        self,
        *,
        patient_user: User,
        payload: ConsentGrantRequest,
    ) -> PatientConsentResponse:
        if payload.doctor_user_id == patient_user.id:
            raise AppError(
                message="You cannot grant consent to your own user account.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_CONSENT_TARGET",
            )

        doctor = self.repo.get_user_with_auth_profile(payload.doctor_user_id)
        if doctor is None or doctor.role != UserRole.DOCTOR.value:
            raise AppError(
                message="Selected doctor account was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="DOCTOR_NOT_FOUND",
            )

        if not doctor.is_active or doctor.account_status != AccountStatus.ACTIVE.value:
            raise AppError(
                message="Consent cannot be granted to a suspended or disabled doctor account.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="DOCTOR_ACCOUNT_INACTIVE",
            )

        if (
            doctor.doctor_auth_profile is None
            or doctor.doctor_auth_profile.verification_status
            != DoctorVerificationStatus.VERIFIED.value
        ):
            raise AppError(
                message="Consent can only be granted to verified doctors.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="DOCTOR_NOT_VERIFIED",
            )

        existing = self.repo.get_active_for_pair(
            patient_user_id=patient_user.id,
            doctor_user_id=doctor.id,
        )
        if existing is not None:
            if not _sync_if_expired(existing, audit=self.audit, actor_user_id=patient_user.id):
                raise AppError(
                    message="An active consent already exists for this doctor. Revoke it first to change scopes.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="ACTIVE_CONSENT_EXISTS",
                )

        consent = PatientConsent(
            patient_user_id=patient_user.id,
            doctor_user_id=doctor.id,
            consent_status=ConsentStatus.ACTIVE.value,
            access_scopes=[scope.value for scope in payload.access_scopes],
            purpose=payload.purpose,
            expires_at=payload.expires_at,
        )
        self.repo.create_consent(consent)
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=doctor.id,
            event_type=AuditEventType.CONSENT_GRANTED,
            resource_type="patient_consent",
            resource_id=str(consent.id),
            metadata={
                "access_scopes": consent.access_scopes,
                "expires_at": payload.expires_at.isoformat() if payload.expires_at else None,
            },
        )
        self.db.commit()
        refreshed = self.repo.get_by_id(consent.id)
        assert refreshed is not None
        return _to_patient_consent_response(refreshed)

    def list_my_consents(self, patient_user: User) -> PatientConsentListData:
        consents = self.repo.list_for_patient(patient_user.id)
        dirty = False
        for entry in consents:
            if _sync_if_expired(entry, audit=self.audit, actor_user_id=patient_user.id):
                dirty = True
        if dirty:
            self.db.commit()
        return PatientConsentListData(
            consents=[_to_patient_consent_response(entry) for entry in consents]
        )

    def get_my_consent_detail(
        self,
        *,
        patient_user: User,
        consent_id: UUID,
    ) -> PatientConsentResponse:
        consent = self.repo.get_by_id(consent_id)
        if consent is None:
            raise AppError(
                message="Consent record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="CONSENT_NOT_FOUND",
            )
        if consent.patient_user_id != patient_user.id:
            raise AppError(
                message="You do not have permission to view another patient's consent.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )
        if _sync_if_expired(consent, audit=self.audit, actor_user_id=patient_user.id):
            self.db.commit()
        return _to_patient_consent_response(consent)

    def revoke_consent(
        self,
        *,
        patient_user: User,
        consent_id: UUID,
        payload: Optional[ConsentRevokeRequest] = None,
    ) -> PatientConsentResponse:
        consent = self.repo.get_by_id(consent_id)
        if consent is None:
            raise AppError(
                message="Consent record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="CONSENT_NOT_FOUND",
            )
        if consent.patient_user_id != patient_user.id:
            raise AppError(
                message="You do not have permission to revoke another patient's consent.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )
        if _sync_if_expired(consent, audit=self.audit, actor_user_id=patient_user.id):
            self.db.commit()
            raise AppError(
                message="Consent has already expired.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONSENT_ALREADY_EXPIRED",
            )
        if consent.consent_status == ConsentStatus.REVOKED.value:
            raise AppError(
                message="Consent has already been revoked.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONSENT_ALREADY_REVOKED",
            )

        now = datetime.now(timezone.utc)
        consent.consent_status = ConsentStatus.REVOKED.value
        consent.revoked_at = now
        consent.revocation_reason = payload.revocation_reason if payload else None
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=consent.doctor_user_id,
            event_type=AuditEventType.CONSENT_REVOKED,
            resource_type="patient_consent",
            resource_id=str(consent.id),
            metadata={"reason": consent.revocation_reason},
        )
        self.db.commit()
        refreshed = self.repo.get_by_id(consent.id)
        assert refreshed is not None
        return _to_patient_consent_response(refreshed)

    def list_doctor_consents(self, doctor_user: User) -> DoctorConsentListData:
        consents = self.repo.list_for_doctor(doctor_user.id)
        dirty = False
        for entry in consents:
            if _sync_if_expired(entry, audit=self.audit, actor_user_id=doctor_user.id):
                dirty = True
        if dirty:
            self.db.commit()

        items = []
        for entry in consents:
            patient = entry.patient
            patient_ref = (
                f"{patient.full_name} (ID: {str(entry.patient_user_id)[:8]})"
                if patient is not None
                else f"Patient {str(entry.patient_user_id)[:8]}"
            )
            items.append(
                DoctorConsentViewItem(
                    consent_id=entry.id,
                    patient_user_id=entry.patient_user_id,
                    patient_reference=patient_ref,
                    consent_status=entry.consent_status,
                    access_scopes=list(entry.access_scopes or []),
                    purpose=entry.purpose,
                    granted_at=entry.granted_at,
                    expires_at=entry.expires_at,
                    revoked_at=entry.revoked_at,
                )
            )
        return DoctorConsentListData(consents=items)
