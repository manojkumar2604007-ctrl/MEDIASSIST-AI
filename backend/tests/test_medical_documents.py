from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Generator
from uuid import UUID

from fastapi.testclient import TestClient
import fitz
from PIL import Image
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
    DocumentOcrJob,
    DoctorVerificationStatus,
    EyeDiagnosis,
    EyeMedicalEncounter,
    OcrJobStatus,
    User,
)
from app.services import ocr_engine
from app.services.medical_document_service import (
    get_medical_document_storage_service,
)
from app.services.storage_service import (
    MAX_MEDICAL_DOCUMENT_BYTES,
    SupabaseStorageService,
)


def _make_digital_pdf(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def _make_scanned_pdf(page_count: int = 1) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (120, 80), color=(240, 240, 240)).save(buf, format="PNG")
    img_bytes = buf.getvalue()
    doc = fitz.open()
    for _ in range(page_count):
        page = doc.new_page()
        page.insert_image(fitz.Rect(20, 20, 200, 140), stream=img_bytes)
    data = doc.tobytes()
    doc.close()
    return data


def _make_encrypted_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Confidential ophthalmic report", fontsize=11)
    data = doc.tobytes(
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner123",
        user_pw="user123",
    )
    doc.close()
    return data


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 48), color=(255, 255, 255)).save(buf, format="PNG")
    return buf.getvalue()


class FakeDocumentStorageService(SupabaseStorageService):
    """In-memory private medical-documents bucket test double."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings, default_bucket="medical-documents")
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

    def download_object(
        self,
        object_key: str,
        *,
        bucket: str | None = None,
    ) -> bytes:
        return self.objects[object_key][0]

    def create_signed_url(
        self,
        object_key: str,
        *,
        bucket: str | None = None,
    ) -> tuple[str, int]:
        return (
            f"https://fake-supabase.local/storage/v1/object/sign/medical-documents/{object_key}?token=signed-doc",
            300,
        )

    def delete_object(
        self,
        object_key: str,
        *,
        bucket: str | None = None,
    ) -> None:
        self.objects.pop(object_key, None)


@pytest.fixture()
def phase7_env(
    tmp_path,
) -> Generator[
    tuple[
        TestClient,
        sessionmaker[Session],
        FakeDocumentStorageService,
        Settings,
    ],
    None,
    None,
]:
    db_file = tmp_path / "test_phase7.db"
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JWT_SECRET_KEY="phase7-isolated-test-signing-key-32-bytes-min",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        FRONTEND_URL="http://localhost:3000",
        COOKIE_SECURE=False,
        COOKIE_SAMESITE="lax",
        OCR_MAX_RETRIES=2,
        OCR_STALE_JOB_MINUTES=5,
    )
    engine = create_engine(
        test_settings.normalized_database_url,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    fake_storage = FakeDocumentStorageService(test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_medical_document_storage_service] = (
        lambda: fake_storage
    )
    login_rate_limiter.clear()

    with TestClient(app) as client:
        yield client, TestingSessionLocal, fake_storage, test_settings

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


def _verify_doctor(SessionLocal: sessionmaker[Session], doctor_id: str) -> None:
    with SessionLocal() as db:
        doctor = db.get(User, UUID(doctor_id))
        assert doctor is not None and doctor.doctor_auth_profile is not None
        doctor.doctor_auth_profile.verification_status = (
            DoctorVerificationStatus.VERIFIED.value
        )
        db.commit()


def _provision_and_login_admin(
    client: TestClient, SessionLocal: sessionmaker[Session]
) -> dict[str, str]:
    with SessionLocal() as db:
        create_admin_account(
            db,
            email="admin@eye.org",
            full_name="Clinic Admin",
            password="AdminStrongPass123!",
        )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@eye.org", "password": "AdminStrongPass123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def test_document_upload_validation_digital_pdf_extraction_and_review(
    phase7_env,
) -> None:
    client, SessionLocal, fake_storage, _settings = phase7_env
    p1_tok, p1_id = _register_and_login(
        client, role="patient", full_name="Pat Doc", email="pdoc@eye.org"
    )
    p2_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat Two", email="pdoc2@eye.org"
    )
    d_unverified_tok, _ = _register_and_login(
        client, role="doctor", full_name="Dr. Pend", email="dpend@clinic.org"
    )
    d_tok, d_id = _register_and_login(
        client, role="doctor", full_name="Dr. Eye", email="deye@clinic.org"
    )
    _verify_doctor(SessionLocal, d_id)
    admin_headers = _provision_and_login_admin(client, SessionLocal)

    p1_headers = {"Authorization": f"Bearer {p1_tok}"}
    p2_headers = {"Authorization": f"Bearer {p2_tok}"}
    d_unverified_headers = {"Authorization": f"Bearer {d_unverified_tok}"}
    d_headers = {"Authorization": f"Bearer {d_tok}"}

    # Reject dangerous HTML, malformed PDF, encrypted PDF, >20 page PDF, and >15 MB file
    assert (
        client.post(
            "/api/v1/documents",
            headers=p1_headers,
            data={"document_type": "EYE_EXAMINATION_REPORT"},
            files={"file": ("bad.html", b"<html>nope</html>", "text/html")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/documents",
            headers=p1_headers,
            data={"document_type": "EYE_EXAMINATION_REPORT"},
            files={"file": ("corrupt.pdf", b"%PDF-1.4 garbage bytes", "application/pdf")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/documents",
            headers=p1_headers,
            data={"document_type": "EYE_EXAMINATION_REPORT"},
            files={"file": ("locked.pdf", _make_encrypted_pdf(), "application/pdf")},
        ).status_code
        == 400
    )
    over_20_pages = _make_digital_pdf([f"Page {i} eye note" for i in range(1, 22)])
    assert (
        client.post(
            "/api/v1/documents",
            headers=p1_headers,
            data={"document_type": "EYE_EXAMINATION_REPORT"},
            files={"file": ("too_long.pdf", over_20_pages, "application/pdf")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/documents",
            headers=p1_headers,
            data={"document_type": "EYE_EXAMINATION_REPORT"},
            files={
                "file": (
                    "oversized.png",
                    b"\x89PNG\r\n\x1a\n" + (b"\x00" * MAX_MEDICAL_DOCUMENT_BYTES),
                    "image/png",
                )
            },
        ).status_code
        == 413
    )

    # Empty PDF handled safely
    empty_pdf = _make_digital_pdf([""])
    empty_up = client.post(
        "/api/v1/documents",
        headers=p1_headers,
        data={"document_type": "OTHER", "document_title": "Blank Check"},
        files={"file": ("blank.pdf", empty_pdf, "application/pdf")},
    )
    assert empty_up.status_code == 201
    empty_id = empty_up.json()["data"]["id"]
    empty_proc = client.post(
        f"/api/v1/documents/{empty_id}/process", headers=p1_headers
    )
    assert empty_proc.status_code == 202
    assert empty_proc.json()["data"]["processing_status"] == "QUEUED"
    empty_status = client.get(
        f"/api/v1/documents/{empty_id}/processing-status", headers=p1_headers
    )
    assert empty_status.status_code == 200
    assert empty_status.json()["data"]["processing_status"] == "COMPLETED"

    # Patient uploads real 2-page digital ophthalmic PDF
    digital_pdf = _make_digital_pdf(
        [
            (
                "Patient Name: Pat Doc\n"
                "Document Date: 2026-12-10\n"
                "Clinic: Vision Care Eye Hospital\n"
                "Physician: Dr. Maya Patel\n"
                "Visual Acuity (OD): 20/25\n"
                "IOP (OD): 18.5 mmHg\n"
            ),
            (
                "Diagnosis: Suspected Ocular Hypertension\n"
                "Medication: Timolol 0.5% Eye Drops\n"
                "Follow-up Date: 2027-01-15\n"
            ),
        ]
    )
    up_res = client.post(
        "/api/v1/documents",
        headers=p1_headers,
        data={
            "document_type": "EYE_EXAMINATION_REPORT",
            "document_title": "December Eye Exam Report",
            "description": "Routine glaucoma screening",
        },
        files={"file": ("eye_exam.pdf", digital_pdf, "application/pdf")},
    )
    assert up_res.status_code == 201
    doc_id = up_res.json()["data"]["id"]
    assert up_res.json()["data"]["page_count"] == 2
    assert len(fake_storage.objects) >= 2

    # Trigger digital PDF extraction (runs even when Tesseract executable is missing)
    proc_res = client.post(
        f"/api/v1/documents/{doc_id}/process", headers=p1_headers
    )
    assert proc_res.status_code == 202
    assert proc_res.json()["data"]["processing_status"] == "QUEUED"
    proc_status = client.get(
        f"/api/v1/documents/{doc_id}/processing-status", headers=p1_headers
    )
    assert proc_status.status_code == 200
    assert proc_status.json()["data"]["processing_status"] == "COMPLETED"

    # Duplicate process without reprocess=true blocked (409)
    assert (
        client.post(
            f"/api/v1/documents/{doc_id}/process", headers=p1_headers
        ).status_code
        == 409
    )

    # Check page-level extracted text & deterministic fields
    pages_res = client.get(
        f"/api/v1/documents/{doc_id}/extracted-text", headers=p1_headers
    )
    assert pages_res.status_code == 200
    pages = pages_res.json()["data"]["pages"]
    assert len(pages) == 2
    assert pages[0]["page_number"] == 1
    assert pages[1]["page_number"] == 2
    assert pages[0]["extraction_method"] == "PDF_TEXT_EXTRACTION"
    assert pages[0]["confidence_score"] is None

    fields_res = client.get(
        f"/api/v1/documents/{doc_id}/extracted-fields", headers=p1_headers
    )
    assert fields_res.status_code == 200
    fields = fields_res.json()["data"]["fields"]
    field_names = {f["field_name"]: f for f in fields}
    assert "visual_acuity_value" in field_names
    assert "20/25" in field_names["visual_acuity_value"]["extracted_value"]
    assert "intraocular_pressure_value" in field_names
    assert "18.5 mmHg" in field_names["intraocular_pressure_value"]["extracted_value"]
    assert field_names["diagnosis_text"]["source_page"] == 2
    assert all(f["review_status"] == "PENDING" for f in fields)

    # Ensure Phase 5 tables were NOT automatically populated
    with SessionLocal() as db:
        assert db.execute(select(EyeMedicalEncounter)).scalars().all() == []
        assert db.execute(select(EyeDiagnosis)).scalars().all() == []

    # Cross-patient & admin & unverified/unconsented doctor denied
    assert (
        client.get(
            f"/api/v1/documents/{doc_id}/extracted-text", headers=p2_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/documents/{doc_id}/download-url", headers=admin_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/documents/doctor/{doc_id}", headers=d_unverified_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/documents/doctor/{doc_id}", headers=d_headers
        ).status_code
        == 403
    )

    # Wrong scope (OCT_REPORTS only) still denied on EYE_EXAMINATION_REPORT
    wrong_c = client.post(
        "/api/v1/consents",
        headers=p1_headers,
        json={
            "doctor_user_id": d_id,
            "access_scopes": [ConsentScope.OCT_REPORTS.value],
        },
    ).json()["data"]["id"]
    assert (
        client.get(
            f"/api/v1/documents/doctor/{doc_id}", headers=d_headers
        ).status_code
        == 403
    )
    client.post(
        f"/api/v1/consents/me/{wrong_c}/revoke",
        headers=p1_headers,
        json={"revocation_reason": "Granting eye records scope"},
    )

    # Grant EYE_MEDICAL_RECORDS consent -> doctor can view, download, accept/correct/reject & complete review
    assert (
        client.post(
            "/api/v1/consents",
            headers=p1_headers,
            json={
                "doctor_user_id": d_id,
                "access_scopes": [ConsentScope.EYE_MEDICAL_RECORDS.value],
            },
        ).status_code
        == 201
    )

    assert (
        client.get(
            f"/api/v1/documents/doctor/{doc_id}", headers=d_headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/documents/{doc_id}/download-url", headers=d_headers
        ).status_code
        == 200
    )

    va_field = field_names["visual_acuity_value"]
    iop_field = field_names["intraocular_pressure_value"]
    dx_field = field_names["diagnosis_text"]

    # Patient CANNOT accept/correct/reject fields
    assert (
        client.post(
            f"/api/v1/documents/{doc_id}/fields/{va_field['id']}/accept",
            headers=p1_headers,
        ).status_code
        == 403
    )

    acc = client.post(
        f"/api/v1/documents/{doc_id}/fields/{va_field['id']}/accept",
        headers=d_headers,
    )
    assert acc.status_code == 200
    assert acc.json()["data"]["review_status"] == "ACCEPTED"

    corr = client.post(
        f"/api/v1/documents/{doc_id}/fields/{iop_field['id']}/correct",
        headers=d_headers,
        json={"corrected_value": "19.0 mmHg (Goldmann)"},
    )
    assert corr.status_code == 200
    corr_data = corr.json()["data"]
    assert corr_data["review_status"] == "CORRECTED"
    assert corr_data["extracted_value"] == iop_field["extracted_value"]
    assert corr_data["corrected_value"] == "19.0 mmHg (Goldmann)"

    rej = client.post(
        f"/api/v1/documents/{doc_id}/fields/{dx_field['id']}/reject",
        headers=d_headers,
    )
    assert rej.status_code == 200
    assert rej.json()["data"]["review_status"] == "REJECTED"

    done_res = client.post(
        f"/api/v1/documents/{doc_id}/complete-review",
        headers=d_headers,
        json={"review_notes": "Verified VA and corrected Goldmann IOP measurement."},
    )
    assert done_res.status_code == 200
    assert done_res.json()["data"]["document_status"] == "REVIEWED"

    # Audit log integrity: events recorded, zero extracted medical text leaked
    with SessionLocal() as db:
        logs = list(db.execute(select(AuditLog)).scalars().all())
        event_types = {log.event_type for log in logs}
        assert AuditEventType.MEDICAL_DOCUMENT_UPLOADED.value in event_types
        assert AuditEventType.OCR_PROCESSING_STARTED.value in event_types
        assert AuditEventType.OCR_PROCESSING_COMPLETED.value in event_types
        assert AuditEventType.OCR_FIELD_ACCEPTED.value in event_types
        assert AuditEventType.OCR_FIELD_CORRECTED.value in event_types
        assert AuditEventType.OCR_FIELD_REJECTED.value in event_types
        assert AuditEventType.DOCUMENT_REVIEW_COMPLETED.value in event_types
        assert AuditEventType.MEDICAL_DOCUMENT_ACCESS_DENIED.value in event_types

        for log in logs:
            meta_str = str(log.metadata_json or {})
            assert "Timolol" not in meta_str
            assert "Goldmann" not in meta_str


def test_tesseract_ocr_mocked_failure_retry_limits_and_stale_recovery(
    phase7_env, monkeypatch
) -> None:
    client, SessionLocal, _fake_storage, _settings = phase7_env
    p_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat OCR", email="pocr@eye.org"
    )
    p_headers = {"Authorization": f"Bearer {p_tok}"}

    # 1. Missing Tesseract / language failure handled cleanly without pretending success
    scanned_up = client.post(
        "/api/v1/documents",
        headers=p_headers,
        data={"document_type": "OCT_REPORT", "document_title": "Scanned OCT"},
        files={"file": ("scan.pdf", _make_scanned_pdf(1), "application/pdf")},
    )
    assert scanned_up.status_code == 201
    scan_doc_id = scanned_up.json()["data"]["id"]

    # Force missing Tesseract check regardless of host PATH
    monkeypatch.setattr(
        ocr_engine,
        "check_tesseract_status",
        lambda settings=None, required_language=None: ocr_engine.TesseractAvailability(
            available=False,
            executable_path=None,
            version=None,
            languages=[],
            error_message="Tesseract OCR executable missing in test.",
        ),
    )

    fail_proc = client.post(
        f"/api/v1/documents/{scan_doc_id}/process", headers=p_headers
    )
    assert fail_proc.status_code == 202
    assert fail_proc.json()["data"]["processing_status"] == "QUEUED"
    fail_status = client.get(
        f"/api/v1/documents/{scan_doc_id}/processing-status", headers=p_headers
    )
    assert fail_status.status_code == 200
    assert fail_status.json()["data"]["processing_status"] == "FAILED"
    assert fail_status.json()["data"]["error_code"] == "TESSERACT_NOT_AVAILABLE"

    # 2. Retry succeeds when Tesseract OCR is mocked/available
    monkeypatch.setattr(
        ocr_engine,
        "_run_tesseract_on_pil_image",
        lambda image, settings=None, language="eng": (
            "Visual Acuity (OS): 6/9\nOCT RNFL: Average thickness 94 um\n",
            91.5,
        ),
    )
    retry_ok = client.post(
        f"/api/v1/documents/{scan_doc_id}/retry", headers=p_headers
    )
    assert retry_ok.status_code == 202
    assert retry_ok.json()["data"]["retry_count"] == 1
    retry_status = client.get(
        f"/api/v1/documents/{scan_doc_id}/processing-status", headers=p_headers
    )
    assert retry_status.status_code == 200
    assert retry_status.json()["data"]["processing_status"] == "COMPLETED"

    text_res = client.get(
        f"/api/v1/documents/{scan_doc_id}/extracted-text", headers=p_headers
    )
    assert text_res.json()["data"]["pages"][0]["extraction_method"] == "TESSERACT_OCR"
    assert text_res.json()["data"]["pages"][0]["confidence_score"] == 91.5

    # 3. Upload PNG image and enforce retry limit + stale job recovery
    png_up = client.post(
        "/api/v1/documents",
        headers=p_headers,
        data={"document_type": "PRESCRIPTION_DOCUMENT"},
        files={"file": ("rx.png", _make_png_bytes(), "image/png")},
    )
    assert png_up.status_code == 201
    png_id = png_up.json()["data"]["id"]

    # Mock Tesseract failure during image OCR to test retry bounds
    def _fail_ocr(*_args, **_kwargs):
        raise ocr_engine.OcrEngineError(
            error_code="TESSERACT_LANGUAGE_MISSING",
            message="Missing eng.traineddata",
        )

    monkeypatch.setattr(ocr_engine, "_run_tesseract_on_pil_image", _fail_ocr)
    assert (
        client.post(f"/api/v1/documents/{png_id}/process", headers=p_headers).status_code
        == 202
    )
    assert (
        client.get(
            f"/api/v1/documents/{png_id}/processing-status", headers=p_headers
        ).json()["data"]["processing_status"]
        == "FAILED"
    )
    assert (
        client.post(f"/api/v1/documents/{png_id}/retry", headers=p_headers)
        .json()["data"]["retry_count"]
        == 1
    )
    assert (
        client.post(f"/api/v1/documents/{png_id}/retry", headers=p_headers)
        .json()["data"]["retry_count"]
        == 2
    )
    # Third retry exceeds OCR_MAX_RETRIES=2
    over_retry = client.post(
        f"/api/v1/documents/{png_id}/retry", headers=p_headers
    )
    assert over_retry.status_code == 400
    assert over_retry.json()["error"]["code"] == "OCR_RETRY_LIMIT_EXCEEDED"

    # Simulate stale active job in DB -> status endpoint recovers it cleanly
    with SessionLocal() as db:
        stale_job = DocumentOcrJob(
            document_id=UUID(png_id),
            processing_status=OcrJobStatus.PROCESSING.value,
            processing_engine="Tesseract OCR",
            processing_started_at=datetime.now(timezone.utc) - timedelta(minutes=25),
            retry_count=0,
        )
        db.add(stale_job)
        db.commit()

    recovered = client.get(
        f"/api/v1/documents/{png_id}/processing-status", headers=p_headers
    )
    assert recovered.status_code == 200
    assert recovered.json()["data"]["processing_status"] == "FAILED"
    assert recovered.json()["data"]["error_code"] == "STALE_JOB_RECOVERED"

    # Unconfigured Supabase Storage -> 503 STORAGE_NOT_CONFIGURED
    app.dependency_overrides[get_medical_document_storage_service] = (
        lambda: SupabaseStorageService(
            Settings(APP_ENV="test", SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY=""),
            default_bucket="medical-documents",
        )
    )
    unconf = client.post(
        "/api/v1/documents",
        headers=p_headers,
        data={"document_type": "OTHER"},
        files={"file": ("note.png", _make_png_bytes(), "image/png")},
    )
    assert unconf.status_code == 503
    assert unconf.json()["error"]["code"] == "STORAGE_NOT_CONFIGURED"
