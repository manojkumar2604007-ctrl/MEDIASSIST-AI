from datetime import datetime, timedelta, timezone
from typing import Generator
from uuid import UUID

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.cli.create_admin import create_admin_account
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import login_rate_limiter
from app.main import app
from app.models import (
    AuditEventType,
    AuditLog,
    Base,
    ConsentScope,
    ConsentStatus,
    DoctorVerificationStatus,
    PatientConsent,
    User,
)
from app.services.consent_service import check_patient_consent
from app.services.storage_service import MAX_VERIFICATION_DOC_BYTES, SupabaseStorageService
from app.services.verification_service import get_verification_storage_service


class FakeVerificationStorageService(SupabaseStorageService):
    """In-memory storage double for private doctor verification documents."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings, default_bucket=settings.SUPABASE_VERIFICATION_BUCKET)
        self.objects: dict[str, tuple[bytes, str]] = {}

    @property
    def is_configured(self) -> bool:
        return True

    def upload_object(
        self,
        *,
        object_key: str,
        content: bytes,
        mime_type: str,
        bucket: str | None = None,
    ) -> str:
        self.objects[object_key] = (content, mime_type)
        return object_key

    def create_signed_url(
        self,
        object_key: str,
        *,
        bucket: str | None = None,
    ) -> tuple[str, int]:
        return (
            f"https://fake-supabase.local/storage/v1/object/sign/doctor-verification-documents/{object_key}?token=doc-signed",
            300,
        )


@pytest.fixture()
def phase4_env(
    tmp_path,
) -> Generator[
    tuple[TestClient, sessionmaker[Session], FakeVerificationStorageService],
    None,
    None,
]:
    db_file = tmp_path / "test_phase4.db"
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JWT_SECRET_KEY="phase4-isolated-test-signing-key-32-bytes-min",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        FRONTEND_URL="http://localhost:3000",
        COOKIE_SECURE=False,
        COOKIE_SAMESITE="lax",
    )
    engine = create_engine(
        test_settings.normalized_database_url,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    fake_storage = FakeVerificationStorageService(test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_verification_storage_service] = lambda: fake_storage
    login_rate_limiter.clear()

    with TestClient(app) as client:
        yield client, TestingSessionLocal, fake_storage

    app.dependency_overrides.clear()
    login_rate_limiter.clear()
    engine.dispose()


def _register_and_login(
    client: TestClient,
    *,
    role: str,
    full_name: str,
    email: str,
    password: str = "StrongPass123!",
) -> tuple[str, str]:
    reg = client.post(
        f"/api/v1/auth/register/{role}",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    data = login.json()["data"]
    return data["access_token"], data["user"]["id"]


def _provision_and_login_admin(
    client: TestClient,
    SessionLocal: sessionmaker[Session],
    email: str = "admin@eye.org",
) -> tuple[str, str]:
    with SessionLocal() as db:
        admin = create_admin_account(
            db,
            email=email,
            full_name="Verification Admin",
            password="AdminStrongPass123!",
        )
        admin_id = str(admin.id)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "AdminStrongPass123!"},
    )
    assert login.status_code == 200
    return login.json()["data"]["access_token"], admin_id


def test_doctor_verification_workflow_documents_history_and_rbac(phase4_env) -> None:
    client, SessionLocal, fake_storage = phase4_env
    d1_tok, d1_id = _register_and_login(
        client, role="doctor", full_name="Dr. Asha Rao", email="rao@clinic.org"
    )
    d2_tok, _ = _register_and_login(
        client, role="doctor", full_name="Dr. Vikram Nair", email="nair@clinic.org"
    )
    p_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat One", email="pat1@eye.org"
    )
    a_tok, _ = _provision_and_login_admin(client, SessionLocal)

    d1_headers = {"Authorization": f"Bearer {d1_tok}"}
    d2_headers = {"Authorization": f"Bearer {d2_tok}"}
    p_headers = {"Authorization": f"Bearer {p_tok}"}
    a_headers = {"Authorization": f"Bearer {a_tok}"}

    # Populate doctor profile for search/detail checks
    client.post(
        "/api/v1/doctors/profile",
        headers=d1_headers,
        json={
            "specialization": "Retina Specialist",
            "qualification": "MBBS, MS",
            "experience_years": 9,
            "medical_registration_number": "MCI-2017-5544",
        },
    )

    # Patient cannot access doctor verification endpoints
    assert client.get("/api/v1/verification/doctor/me", headers=p_headers).status_code == 403
    assert client.post("/api/v1/verification/doctor/submit", headers=p_headers).status_code == 403

    # Reject invalid file types (MZ executable disguised as PDF, .svg, .webp) and > 5 MB
    assert (
        client.post(
            "/api/v1/verification/doctor/me/documents",
            headers=d1_headers,
            data={"document_type": "medical_registration_certificate"},
            files={"file": ("reg.pdf", b"MZ\x90\x00evil", "application/pdf")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/verification/doctor/me/documents",
            headers=d1_headers,
            data={"document_type": "medical_registration_certificate"},
            files={"file": ("reg.svg", b"<svg/>", "image/svg+xml")},
        ).status_code
        == 400
    )
    oversized_pdf = b"%PDF-1.4\n" + (b"x" * (MAX_VERIFICATION_DOC_BYTES + 10))
    assert (
        client.post(
            "/api/v1/verification/doctor/me/documents",
            headers=d1_headers,
            data={"document_type": "medical_registration_certificate"},
            files={"file": ("huge.pdf", oversized_pdf, "application/pdf")},
        ).status_code
        == 413
    )

    # Reject path traversal filename
    assert (
        client.post(
            "/api/v1/verification/doctor/me/documents",
            headers=d1_headers,
            data={"document_type": "medical_registration_certificate"},
            files={"file": ("../../etc/reg_cert.pdf", b"%PDF-1.4\nvalid-cert", "application/pdf")},
        ).status_code
        == 400
    )

    # Upload valid PDF
    up_pdf = client.post(
        "/api/v1/verification/doctor/me/documents",
        headers=d1_headers,
        data={"document_type": "medical_registration_certificate"},
        files={"file": ("reg_cert.pdf", b"%PDF-1.4\nvalid-cert", "application/pdf")},
    )
    assert up_pdf.status_code == 201
    doc1_id = up_pdf.json()["data"]["id"]
    assert "signed" in up_pdf.json()["data"]["signed_url"]
    assert len(fake_storage.objects) == 1

    # Submit application
    sub1 = client.post("/api/v1/verification/doctor/submit", headers=d1_headers)
    assert sub1.status_code == 201
    app1_id = sub1.json()["data"]["id"]
    assert sub1.json()["data"]["application_status"] == "pending"

    # Duplicate active submission rejected
    assert client.post("/api/v1/verification/doctor/submit", headers=d1_headers).status_code == 409

    # Doctor cannot approve themselves or access admin endpoints
    assert (
        client.post(
            f"/api/v1/admin/verifications/doctors/{app1_id}/approve",
            headers=d1_headers,
        ).status_code
        == 403
    )
    # Other doctor cannot access d1's document URL
    assert (
        client.get(
            f"/api/v1/verification/doctor/me/documents/{doc1_id}/url",
            headers=d2_headers,
        ).status_code
        == 403
    )

    # Admin lists, searches, views detail, starts review, requests resubmission
    list_res = client.get(
        "/api/v1/admin/verifications/doctors?status=pending&search=MCI-2017-5544",
        headers=a_headers,
    )
    assert list_res.status_code == 200
    assert list_res.json()["data"]["total"] == 1

    detail_res = client.get(
        f"/api/v1/admin/verifications/doctors/{app1_id}",
        headers=a_headers,
    )
    assert detail_res.status_code == 200
    assert len(detail_res.json()["data"]["application"]["documents"]) == 1

    assert (
        client.post(
            f"/api/v1/admin/verifications/doctors/{app1_id}/review",
            headers=a_headers,
        ).json()["data"]["application_status"]
        == "under_review"
    )
    # Doctor cannot upload docs while UNDER_REVIEW
    assert (
        client.post(
            "/api/v1/verification/doctor/me/documents",
            headers=d1_headers,
            data={"document_type": "supporting_document"},
            files={"file": ("extra.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        ).status_code
        == 409
    )

    # Admin requests resubmission (reason required)
    assert (
        client.post(
            f"/api/v1/admin/verifications/doctors/{app1_id}/request-resubmission",
            headers=a_headers,
            json={"reason": "no"},
        ).status_code
        == 422
    )
    resub_req = client.post(
        f"/api/v1/admin/verifications/doctors/{app1_id}/request-resubmission",
        headers=a_headers,
        json={"reason": "Please upload clearer registration scan."},
    )
    assert resub_req.status_code == 200
    assert resub_req.json()["data"]["application_status"] == "resubmission_required"

    # Doctor uploads corrected document and resubmits
    up_png = client.post(
        "/api/v1/verification/doctor/me/documents",
        headers=d1_headers,
        data={"document_type": "medical_registration_certificate"},
        files={"file": ("clear_reg.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert up_png.status_code == 201
    resub = client.post("/api/v1/verification/doctor/submit", headers=d1_headers)
    assert resub.status_code == 201
    assert resub.json()["data"]["application_status"] == "pending"

    # Admin rejects application -> preserves rejected record in history
    rej = client.post(
        f"/api/v1/admin/verifications/doctors/{app1_id}/reject",
        headers=a_headers,
        json={"reason": "Registration number mismatch with state registry."},
    )
    assert rej.status_code == 200
    assert rej.json()["data"]["application_status"] == "rejected"

    # Doctor submits a brand-new application after rejection, admin approves
    up_new = client.post(
        "/api/v1/verification/doctor/me/documents",
        headers=d1_headers,
        data={"document_type": "medical_qualification_certificate"},
        files={"file": ("degree.pdf", b"%PDF-1.4\ndegree", "application/pdf")},
    )
    assert up_new.status_code == 201
    sub2 = client.post("/api/v1/verification/doctor/submit", headers=d1_headers)
    assert sub2.status_code == 201
    app2_id = sub2.json()["data"]["id"]
    assert app2_id != app1_id

    app_res = client.post(
        f"/api/v1/admin/verifications/doctors/{app2_id}/approve",
        headers=a_headers,
        json={"admin_notes": "All credentials verified."},
    )
    assert app_res.status_code == 200
    assert app_res.json()["data"]["application_status"] == "verified"

    # Doctor history has 2 preserved applications
    hist_res = client.get("/api/v1/verification/doctor/me/history", headers=d1_headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()["data"]["applications"]) == 2
    assert (
        client.get("/api/v1/verification/doctor/me", headers=d1_headers).json()["data"][
            "verification_status"
        ]
        == DoctorVerificationStatus.VERIFIED.value
    )


def test_patient_consent_workflow_validation_revocation_and_authorization(phase4_env) -> None:
    client, SessionLocal, _ = phase4_env
    d_unverified_tok, d_unverified_id = _register_and_login(
        client, role="doctor", full_name="Dr. Pending", email="pending@clinic.org"
    )
    d_verified_tok, d_verified_id = _register_and_login(
        client, role="doctor", full_name="Dr. Verified", email="verified@clinic.org"
    )
    d_other_tok, _ = _register_and_login(
        client, role="doctor", full_name="Dr. Other", email="otherdoc@clinic.org"
    )
    p1_tok, p1_id = _register_and_login(
        client, role="patient", full_name="Patient One", email="p1@eye.org"
    )
    p2_tok, _ = _register_and_login(
        client, role="patient", full_name="Patient Two", email="p2@eye.org"
    )
    a_tok, _ = _provision_and_login_admin(client, SessionLocal)

    p1_headers = {"Authorization": f"Bearer {p1_tok}"}
    p2_headers = {"Authorization": f"Bearer {p2_tok}"}
    dv_headers = {"Authorization": f"Bearer {d_verified_tok}"}
    do_headers = {"Authorization": f"Bearer {d_other_tok}"}
    a_headers = {"Authorization": f"Bearer {a_tok}"}

    # Verify only d_verified
    sub = client.post("/api/v1/verification/doctor/submit", headers=dv_headers)
    app_id = sub.json()["data"]["id"]
    assert (
        client.post(
            f"/api/v1/admin/verifications/doctors/{app_id}/approve",
            headers=a_headers,
        ).status_code
        == 200
    )

    # Unverified doctor excluded from directory and rejected on consent grant
    dir_res = client.get("/api/v1/consents/doctors/directory", headers=p1_headers)
    assert dir_res.status_code == 200
    dir_ids = [d["doctor_user_id"] for d in dir_res.json()["data"]["doctors"]]
    assert d_verified_id in dir_ids
    assert d_unverified_id not in dir_ids

    assert (
        client.post(
            "/api/v1/consents",
            headers=p1_headers,
            json={
                "doctor_user_id": d_unverified_id,
                "access_scopes": ["EYE_MEDICAL_RECORDS"],
            },
        ).status_code
        == 400
    )

    # Doctor and admin cannot grant consent on behalf of a patient
    assert (
        client.post(
            "/api/v1/consents",
            headers=dv_headers,
            json={"doctor_user_id": d_verified_id, "access_scopes": ["EYE_MEDICAL_RECORDS"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/consents",
            headers=a_headers,
            json={"doctor_user_id": d_verified_id, "access_scopes": ["EYE_MEDICAL_RECORDS"]},
        ).status_code
        == 403
    )

    # Invalid scope and past expiry rejected
    assert (
        client.post(
            "/api/v1/consents",
            headers=p1_headers,
            json={"doctor_user_id": d_verified_id, "access_scopes": ["INVALID_SCOPE"]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/consents",
            headers=p1_headers,
            json={
                "doctor_user_id": d_verified_id,
                "access_scopes": ["EYE_MEDICAL_RECORDS"],
                "expires_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
            },
        ).status_code
        == 422
    )

    # Patient grants valid consent with two scopes
    future_expiry = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    grant_res = client.post(
        "/api/v1/consents",
        headers=p1_headers,
        json={
            "doctor_user_id": d_verified_id,
            "access_scopes": ["EYE_MEDICAL_RECORDS", "OCT_REPORTS"],
            "purpose": "Retina consultation",
            "expires_at": future_expiry,
        },
    )
    assert grant_res.status_code == 201
    consent_id = grant_res.json()["data"]["id"]
    assert grant_res.json()["data"]["consent_status"] == "active"

    # Patient 2 cannot view or revoke Patient 1's consent
    assert client.get(f"/api/v1/consents/me/{consent_id}", headers=p2_headers).status_code == 403
    assert (
        client.post(f"/api/v1/consents/me/{consent_id}/revoke", headers=p2_headers).status_code
        == 403
    )

    # Doctor sees only their own received consents
    doc_consents = client.get("/api/v1/consents/doctor/me", headers=dv_headers)
    assert doc_consents.status_code == 200
    assert len(doc_consents.json()["data"]["consents"]) == 1
    other_doc_consents = client.get("/api/v1/consents/doctor/me", headers=do_headers)
    assert len(other_doc_consents.json()["data"]["consents"]) == 0

    # check_patient_consent unit checks
    with SessionLocal() as db:
        # Allowed scope passes
        ok = check_patient_consent(
            db,
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_verified_id),
            required_scope=ConsentScope.OCT_REPORTS,
        )
        assert ok.authorized is True

        # Missing scope denied
        missing_scope = check_patient_consent(
            db,
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_verified_id),
            required_scope=ConsentScope.PRESCRIPTIONS,
        )
        assert missing_scope.authorized is False

        # Unverified doctor denied
        unverified_check = check_patient_consent(
            db,
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_unverified_id),
            required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
        )
        assert unverified_check.authorized is False

    # Patient revokes consent -> immediate denial & record preserved
    rev_res = client.post(
        f"/api/v1/consents/me/{consent_id}/revoke",
        headers=p1_headers,
        json={"revocation_reason": "Switching clinic"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["data"]["consent_status"] == "revoked"

    with SessionLocal() as db:
        revoked_check = check_patient_consent(
            db,
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_verified_id),
            required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
        )
        assert revoked_check.authorized is False

        # Simulate expired consent directly in DB and verify expiration enforcement
        expired_consent = PatientConsent(
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_verified_id),
            consent_status=ConsentStatus.ACTIVE.value,
            access_scopes=[ConsentScope.FUNDUS_IMAGES.value],
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        db.add(expired_consent)
        db.commit()

        exp_check = check_patient_consent(
            db,
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_verified_id),
            required_scope=ConsentScope.FUNDUS_IMAGES,
        )
        assert exp_check.authorized is False
        assert "expired" in exp_check.reason.lower()

        db.refresh(expired_consent)
        assert expired_consent.consent_status == ConsentStatus.EXPIRED.value

    # Audit log checks: admin can view, non-admin forbidden, mutation routes do not exist (405)
    assert client.get("/api/v1/admin/audit-logs", headers=p1_headers).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=dv_headers).status_code == 403
    assert client.post("/api/v1/admin/audit-logs", headers=a_headers, json={}).status_code == 405
    assert client.delete("/api/v1/admin/audit-logs", headers=a_headers).status_code == 405

    audit_res = client.get("/api/v1/admin/audit-logs", headers=a_headers)
    assert audit_res.status_code == 200
    event_types = {item["event_type"] for item in audit_res.json()["data"]["logs"]}
    assert {
        AuditEventType.DOCTOR_APPLICATION_SUBMITTED.value,
        AuditEventType.VERIFICATION_APPROVED.value,
        AuditEventType.CONSENT_GRANTED.value,
        AuditEventType.CONSENT_REVOKED.value,
        AuditEventType.CONSENT_EXPIRED.value,
        AuditEventType.UNAUTHORIZED_CONSENT_ACCESS_ATTEMPT.value,
    }.issubset(event_types)

    # Check suspended doctor is also denied even if verified
    with SessionLocal() as db:
        doc_user = db.execute(select(User).where(User.id == UUID(d_verified_id))).scalar_one()
        doc_user.account_status = "suspended"
        db.commit()
        suspended_check = check_patient_consent(
            db,
            patient_user_id=UUID(p1_id),
            doctor_user_id=UUID(d_verified_id),
            required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
        )
        assert suspended_check.authorized is False
