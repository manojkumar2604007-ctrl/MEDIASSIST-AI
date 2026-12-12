from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.consent import ConsentScope, ConsentStatus, PatientConsent
from app.models.medical_document import (
    DocumentExtractedField,
    DocumentExtractedText,
    DocumentOcrJob,
    MedicalDocument,
    OcrJobStatus,
)
from app.models.medical_record import EyeMedicalEncounter


class MedicalDocumentRepository:
    """Data access layer for Phase 7 medical documents, OCR jobs, text pages, and candidate fields."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_encounter_by_id(
        self, encounter_id: UUID
    ) -> Optional[EyeMedicalEncounter]:
        stmt = select(EyeMedicalEncounter).where(
            EyeMedicalEncounter.id == encounter_id
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_document(self, doc: MedicalDocument) -> MedicalDocument:
        self.db.add(doc)
        self.db.flush()
        return doc

    def get_document_by_id(
        self, document_id: UUID
    ) -> Optional[MedicalDocument]:
        stmt = (
            select(MedicalDocument)
            .options(
                joinedload(MedicalDocument.patient),
                joinedload(MedicalDocument.uploaded_by),
                joinedload(MedicalDocument.reviewed_by),
                joinedload(MedicalDocument.ocr_jobs),
                joinedload(MedicalDocument.extracted_pages),
                joinedload(MedicalDocument.extracted_fields).joinedload(
                    DocumentExtractedField.reviewed_by
                ),
            )
            .where(MedicalDocument.id == document_id)
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def list_documents_for_patient(
        self,
        patient_user_id: UUID,
        *,
        document_type: Optional[str] = None,
        document_status: Optional[str] = None,
        include_archived: bool = False,
    ) -> list[MedicalDocument]:
        stmt = (
            select(MedicalDocument)
            .options(
                joinedload(MedicalDocument.patient),
                joinedload(MedicalDocument.uploaded_by),
                joinedload(MedicalDocument.reviewed_by),
                joinedload(MedicalDocument.ocr_jobs),
                joinedload(MedicalDocument.extracted_fields),
            )
            .where(MedicalDocument.patient_user_id == patient_user_id)
        )
        if document_type:
            stmt = stmt.where(MedicalDocument.document_type == document_type)
        if document_status:
            stmt = stmt.where(MedicalDocument.document_status == document_status)
        if not include_archived and document_status != "ARCHIVED":
            stmt = stmt.where(MedicalDocument.document_status != "ARCHIVED")
        stmt = stmt.order_by(MedicalDocument.uploaded_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())

    def list_doctor_active_document_consents(
        self, doctor_user_id: UUID
    ) -> list[PatientConsent]:
        allowed_doc_scopes = {
            ConsentScope.EYE_MEDICAL_RECORDS.value,
            ConsentScope.OCT_REPORTS.value,
            ConsentScope.FUNDUS_IMAGES.value,
            ConsentScope.VISION_TESTS.value,
        }
        stmt = (
            select(PatientConsent)
            .options(joinedload(PatientConsent.patient))
            .where(
                PatientConsent.doctor_user_id == doctor_user_id,
                PatientConsent.consent_status == ConsentStatus.ACTIVE.value,
                PatientConsent.revoked_at.is_(None),
            )
            .order_by(PatientConsent.granted_at.desc())
        )
        consents = list(self.db.execute(stmt).scalars().unique().all())
        return [
            c
            for c in consents
            if bool(set(c.access_scopes or []) & allowed_doc_scopes)
        ]

    # OCR Jobs
    def create_ocr_job(self, job: DocumentOcrJob) -> DocumentOcrJob:
        self.db.add(job)
        self.db.flush()
        return job

    def get_ocr_job_by_id(self, job_id: UUID) -> Optional[DocumentOcrJob]:
        stmt = (
            select(DocumentOcrJob)
            .options(joinedload(DocumentOcrJob.document))
            .where(DocumentOcrJob.id == job_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_latest_job_for_document(
        self, document_id: UUID
    ) -> Optional[DocumentOcrJob]:
        stmt = (
            select(DocumentOcrJob)
            .where(DocumentOcrJob.document_id == document_id)
            .order_by(DocumentOcrJob.created_at.desc())
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_jobs_for_document(
        self, document_id: UUID
    ) -> list[DocumentOcrJob]:
        stmt = (
            select(DocumentOcrJob)
            .where(DocumentOcrJob.document_id == document_id)
            .order_by(DocumentOcrJob.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def count_active_processing_jobs(self) -> int:
        stmt = select(func.count(DocumentOcrJob.id)).where(
            DocumentOcrJob.processing_status == OcrJobStatus.PROCESSING.value
        )
        return int(self.db.execute(stmt).scalar_one() or 0)

    # Extracted Pages & Fields
    def add_extracted_page(
        self, page: DocumentExtractedText
    ) -> DocumentExtractedText:
        self.db.add(page)
        self.db.flush()
        return page

    def list_extracted_pages_for_document(
        self, document_id: UUID
    ) -> list[DocumentExtractedText]:
        latest_completed_stmt = (
            select(DocumentOcrJob.id)
            .where(
                DocumentOcrJob.document_id == document_id,
                DocumentOcrJob.processing_status == OcrJobStatus.COMPLETED.value,
            )
            .order_by(DocumentOcrJob.created_at.desc())
            .limit(1)
        )
        latest_job_id = self.db.execute(latest_completed_stmt).scalar_one_or_none()
        if latest_job_id is None:
            return []
        stmt = (
            select(DocumentExtractedText)
            .where(
                DocumentExtractedText.document_id == document_id,
                DocumentExtractedText.ocr_job_id == latest_job_id,
            )
            .order_by(DocumentExtractedText.page_number.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def delete_pending_unreviewed_fields(self, document_id: UUID) -> None:
        stmt = select(DocumentExtractedField).where(
            DocumentExtractedField.document_id == document_id,
            DocumentExtractedField.review_status == "PENDING",
        )
        for field in self.db.execute(stmt).scalars().all():
            self.db.delete(field)

    def add_extracted_field(
        self, field: DocumentExtractedField
    ) -> DocumentExtractedField:
        self.db.add(field)
        self.db.flush()
        return field

    def get_extracted_field_by_id(
        self, document_id: UUID, field_id: UUID
    ) -> Optional[DocumentExtractedField]:
        stmt = (
            select(DocumentExtractedField)
            .options(joinedload(DocumentExtractedField.reviewed_by))
            .where(
                DocumentExtractedField.id == field_id,
                DocumentExtractedField.document_id == document_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_extracted_fields_for_document(
        self, document_id: UUID
    ) -> list[DocumentExtractedField]:
        stmt = (
            select(DocumentExtractedField)
            .options(joinedload(DocumentExtractedField.reviewed_by))
            .where(DocumentExtractedField.document_id == document_id)
            .order_by(
                DocumentExtractedField.source_page.asc(),
                DocumentExtractedField.created_at.asc(),
            )
        )
        return list(self.db.execute(stmt).scalars().unique().all())
