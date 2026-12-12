from typing import Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.doctor_auth_profile import DoctorAuthProfile, DoctorVerificationStatus
from app.models.doctor_profile import DoctorProfile
from app.models.user import User
from app.models.verification import (
    DoctorVerificationApplication,
    DoctorVerificationDocument,
)


class VerificationRepository:
    """Data access layer for doctor verification applications and documents."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_latest_application_for_doctor(
        self,
        doctor_user_id: UUID,
    ) -> Optional[DoctorVerificationApplication]:
        active_stmt = (
            select(DoctorVerificationApplication)
            .options(joinedload(DoctorVerificationApplication.documents))
            .where(
                DoctorVerificationApplication.doctor_user_id == doctor_user_id,
                DoctorVerificationApplication.application_status != DoctorVerificationStatus.REJECTED.value,
            )
            .order_by(
                DoctorVerificationApplication.created_at.desc(),
                DoctorVerificationApplication.submitted_at.desc(),
            )
            .limit(1)
        )
        active = self.db.execute(active_stmt).scalars().unique().one_or_none()
        if active is not None:
            return active

        stmt = (
            select(DoctorVerificationApplication)
            .options(joinedload(DoctorVerificationApplication.documents))
            .where(DoctorVerificationApplication.doctor_user_id == doctor_user_id)
            .order_by(
                DoctorVerificationApplication.created_at.desc(),
                DoctorVerificationApplication.submitted_at.desc(),
            )
            .limit(1)
        )
        return self.db.execute(stmt).scalars().unique().one_or_none()

    def list_applications_for_doctor(
        self,
        doctor_user_id: UUID,
    ) -> list[DoctorVerificationApplication]:
        stmt = (
            select(DoctorVerificationApplication)
            .options(joinedload(DoctorVerificationApplication.documents))
            .where(DoctorVerificationApplication.doctor_user_id == doctor_user_id)
            .order_by(
                DoctorVerificationApplication.created_at.desc(),
                DoctorVerificationApplication.submitted_at.desc(),
            )
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def get_application_by_id(
        self,
        application_id: UUID,
    ) -> Optional[DoctorVerificationApplication]:
        stmt = (
            select(DoctorVerificationApplication)
            .options(
                joinedload(DoctorVerificationApplication.documents),
                joinedload(DoctorVerificationApplication.doctor).joinedload(User.doctor_profile),
                joinedload(DoctorVerificationApplication.doctor).joinedload(User.doctor_auth_profile),
            )
            .where(DoctorVerificationApplication.id == application_id)
        )
        return self.db.execute(stmt).scalars().unique().one_or_none()

    def get_document_by_id(
        self,
        document_id: UUID,
    ) -> Optional[DoctorVerificationDocument]:
        stmt = select(DoctorVerificationDocument).where(
            DoctorVerificationDocument.id == document_id
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_documents_for_application(
        self,
        application_id: UUID,
    ) -> list[DoctorVerificationDocument]:
        stmt = (
            select(DoctorVerificationDocument)
            .where(DoctorVerificationDocument.application_id == application_id)
            .order_by(DoctorVerificationDocument.uploaded_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def create_application(
        self,
        application: DoctorVerificationApplication,
    ) -> DoctorVerificationApplication:
        self.db.add(application)
        self.db.flush()
        return application

    def create_document(
        self,
        document: DoctorVerificationDocument,
    ) -> DoctorVerificationDocument:
        self.db.add(document)
        self.db.flush()
        return document

    def sync_doctor_auth_status(
        self,
        doctor_user_id: UUID,
        status_value: DoctorVerificationStatus,
    ) -> DoctorAuthProfile:
        stmt = select(DoctorAuthProfile).where(
            DoctorAuthProfile.user_id == doctor_user_id
        )
        auth_profile = self.db.execute(stmt).scalar_one_or_none()
        if auth_profile is None:
            auth_profile = DoctorAuthProfile(
                user_id=doctor_user_id,
                verification_status=status_value.value,
            )
            self.db.add(auth_profile)
        else:
            auth_profile.verification_status = status_value.value
        self.db.flush()
        return auth_profile

    def list_applications_admin(
        self,
        *,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DoctorVerificationApplication], int]:
        stmt = (
            select(DoctorVerificationApplication)
            .join(User, DoctorVerificationApplication.doctor_user_id == User.id)
            .outerjoin(DoctorProfile, DoctorProfile.user_id == User.id)
            .options(
                joinedload(DoctorVerificationApplication.documents),
                joinedload(DoctorVerificationApplication.doctor).joinedload(User.doctor_profile),
            )
        )

        filters = []
        if status_filter:
            filters.append(DoctorVerificationApplication.application_status == status_filter)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    DoctorProfile.medical_registration_number.ilike(pattern),
                )
            )
        if filters:
            stmt = stmt.where(*filters)

        all_matching = list(
            self.db.execute(
                stmt.order_by(
                    DoctorVerificationApplication.submitted_at.desc(),
                    DoctorVerificationApplication.created_at.desc(),
                )
            )
            .scalars()
            .unique()
            .all()
        )
        total = len(all_matching)
        return all_matching[offset : offset + limit], total
