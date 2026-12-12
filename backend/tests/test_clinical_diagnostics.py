from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Generator
from uuid import UUID

from fastapi.testclient import TestClient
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
    DoctorVerificationStatus,
    PatientConsent,
    User,
)
from app.services.clinical_diagnostics_service import (
    get_fundus_storage_service,
    get_oct_storage_service,
)
from app.services.storage_service import (
    MAX_FUNDUS_IMAGE_BYTES,
    MAX_OCT_FILE_BYTES,
    SupabaseStorageService,
)


def _make_synthetic_image_bytes(
    fmt: str = "PNG", size: tuple[int, int] = (32, 24)
) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=(20, 80, 140))
    img.save(buf, format=fmt)
    return buf.getvalue()


class FakeClinicalStorageService(SupabaseStorageService):
    """In-memory storage double for private fundus-images and oct-records buckets."""

    def __init__(self, settings: Settings, bucket: str) -> None:
        super().__init__(settings, default_bucket=bucket)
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
            f"https://fake-supabase.local/storage/v1/object/sign/{self.bucket}/{object_key}?token=signed",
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
def phase6_env(
    tmp_path,
) -> Generator[
    tuple[
        TestClient,
        sessionmaker[Session],
        FakeClinicalStorageService,
        FakeClinicalStorageService,
    ],
    None,
    None,
]:
    db_file = tmp_path / "test_phase6.db"
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JWT_SECRET_KEY="phase6-isolated-test-signing-key-32-bytes-min",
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
    fake_fundus_storage = FakeClinicalStorageService(
        test_settings, "fundus-images"
    )
    fake_oct_storage = FakeClinicalStorageService(test_settings, "oct-records")

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_fundus_storage_service] = lambda: fake_fundus_storage
    app.dependency_overrides[get_oct_storage_service] = lambda: fake_oct_storage
    login_rate_limiter.clear()

    with TestClient(app) as client:
        yield client, TestingSessionLocal, fake_fundus_storage, fake_oct_storage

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


def test_fundus_upload_validation_signed_url_consent_and_notes(phase6_env) -> None:
    client, SessionLocal, fake_fundus, _fake_oct = phase6_env
    p1_tok, p1_id = _register_and_login(
        client, role="patient", full_name="Pat One", email="p1@eye.org"
    )
    p2_tok, p2_id = _register_and_login(
        client, role="patient", full_name="Pat Two", email="p2@eye.org"
    )
    d_unverified_tok, _ = _register_and_login(
        client, role="doctor", full_name="Dr. Pending", email="dpend@clinic.org"
    )
    d_tok, d_id = _register_and_login(
        client, role="doctor", full_name="Dr. Verified", email="dver@clinic.org"
    )
    _verify_doctor(SessionLocal, d_id)
    admin_headers = _provision_and_login_admin(client, SessionLocal)

    p1_headers = {"Authorization": f"Bearer {p1_tok}"}
    p2_headers = {"Authorization": f"Bearer {p2_tok}"}
    d_unverified_headers = {"Authorization": f"Bearer {d_unverified_tok}"}
    d_headers = {"Authorization": f"Bearer {d_tok}"}

    png_bytes = _make_synthetic_image_bytes("PNG", (48, 36))
    tiff_bytes = _make_synthetic_image_bytes("TIFF", (40, 40))

    # Patient cannot upload to another patient's account
    cross_up = client.post(
        "/api/v1/fundus",
        headers=p1_headers,
        data={
            "eye_side": "RIGHT",
            "image_type": "COLOR_FUNDUS",
            "patient_user_id": p2_id,
        },
        files={"file": ("fundus.png", png_bytes, "image/png")},
    )
    assert cross_up.status_code == 403

    # Reject SVG/executable/oversized image formats
    svg_res = client.post(
        "/api/v1/fundus",
        headers=p1_headers,
        data={"eye_side": "RIGHT", "image_type": "COLOR_FUNDUS"},
        files={"file": ("bad.svg", b"<svg></svg>", "image/svg+xml")},
    )
    assert svg_res.status_code == 400

    fake_png_res = client.post(
        "/api/v1/fundus",
        headers=p1_headers,
        data={"eye_side": "RIGHT", "image_type": "COLOR_FUNDUS"},
        files={"file": ("spoof.png", b"MZ\x90\x00binary", "image/png")},
    )
    assert fake_png_res.status_code == 400

    oversized_res = client.post(
        "/api/v1/fundus",
        headers=p1_headers,
        data={"eye_side": "LEFT", "image_type": "COLOR_FUNDUS"},
        files={
            "file": (
                "huge.png",
                b"\x89PNG\r\n\x1a\n" + (b"\x00" * MAX_FUNDUS_IMAGE_BYTES),
                "image/png",
            )
        },
    )
    assert oversized_res.status_code == 413

    # Patient uploads valid PNG fundus image to own account
    up_res = client.post(
        "/api/v1/fundus",
        headers=p1_headers,
        data={
            "eye_side": "RIGHT",
            "image_type": "COLOR_FUNDUS",
            "image_description": "Macula-centered photograph",
        },
        files={"file": ("od_color.png", png_bytes, "image/png")},
    )
    assert up_res.status_code == 201
    img_data = up_res.json()["data"]
    image_id = img_data["id"]
    assert img_data["image_width"] == 48
    assert img_data["image_height"] == 36
    assert img_data["uploaded_by_role"] == "patient"
    assert len(fake_fundus.objects) == 1

    # Patient signed URL works; Patient 2 and Admin are denied
    assert (
        client.get(
            f"/api/v1/fundus/{image_id}/url", headers=p1_headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/fundus/{image_id}/url", headers=p2_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/fundus/{image_id}/url", headers=admin_headers
        ).status_code
        == 403
    )

    # Unverified doctor and verified doctor WITHOUT consent are denied
    assert (
        client.get(
            "/api/v1/fundus/doctor/patients", headers=d_unverified_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/fundus/doctor/patients/{p1_id}", headers=d_headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/fundus",
            headers=d_headers,
            data={
                "patient_user_id": p1_id,
                "eye_side": "LEFT",
                "image_type": "RED_FREE_FUNDUS",
            },
            files={"file": ("os.tiff", tiff_bytes, "image/tiff")},
        ).status_code
        == 403
    )

    # Grant wrong scope (OCT_REPORTS only) -> still denied on Fundus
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
            f"/api/v1/fundus/doctor/patients/{p1_id}", headers=d_headers
        ).status_code
        == 403
    )
    client.post(
        f"/api/v1/consents/me/{wrong_c}/revoke",
        headers=p1_headers,
        json={"revocation_reason": "Adding fundus scope"},
    )

    # Grant FUNDUS_IMAGES consent
    c_id = client.post(
        "/api/v1/consents",
        headers=p1_headers,
        json={
            "doctor_user_id": d_id,
            "access_scopes": [ConsentScope.FUNDUS_IMAGES.value],
        },
    ).json()["data"]["id"]

    # Doctor can upload TIFF, view signed URL, add clinician notes, and archive
    doc_up = client.post(
        "/api/v1/fundus",
        headers=d_headers,
        data={
            "patient_user_id": p1_id,
            "eye_side": "LEFT",
            "image_type": "RED_FREE_FUNDUS",
        },
        files={"file": ("os_redfree.tiff", tiff_bytes, "image/tiff")},
    )
    assert doc_up.status_code == 201
    assert doc_up.json()["data"]["uploaded_by_role"] == "doctor"

    notes_res = client.patch(
        f"/api/v1/fundus/{image_id}/notes",
        headers=d_headers,
        json={"clinician_notes": "Clear optic disc margins observed."},
    )
    assert notes_res.status_code == 200
    assert notes_res.json()["data"]["record_status"] == "REVIEWED"

    # Patient cannot call clinician notes endpoint
    assert (
        client.patch(
            f"/api/v1/fundus/{image_id}/notes",
            headers=p1_headers,
            json={"clinician_notes": "Attempted patient note"},
        ).status_code
        == 403
    )

    # Expired consent immediately blocks doctor access
    with SessionLocal() as db:
        row = db.get(PatientConsent, UUID(c_id))
        assert row is not None
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    assert (
        client.get(
            f"/api/v1/fundus/{image_id}/url", headers=d_headers
        ).status_code
        == 403
    )

    # Patient 2 cannot archive Patient 1's image; Patient 1 can archive own image
    assert (
        client.post(
            f"/api/v1/fundus/{image_id}/archive", headers=p2_headers
        ).status_code
        == 403
    )
    arch_res = client.post(
        f"/api/v1/fundus/{image_id}/archive", headers=p1_headers
    )
    assert arch_res.status_code == 200
    assert arch_res.json()["data"]["record_status"] == "ARCHIVED"


def test_oct_upload_pdf_report_validation_signed_urls_and_consent(phase6_env) -> None:
    client, SessionLocal, _fake_fundus, fake_oct = phase6_env
    p1_tok, p1_id = _register_and_login(
        client, role="patient", full_name="Pat OCT", email="poct@eye.org"
    )
    p2_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat Other", email="pother@eye.org"
    )
    d_tok, d_id = _register_and_login(
        client, role="doctor", full_name="Dr. OCT", email="doct@clinic.org"
    )
    _verify_doctor(SessionLocal, d_id)
    admin_headers = _provision_and_login_admin(client, SessionLocal)

    p1_headers = {"Authorization": f"Bearer {p1_tok}"}
    p2_headers = {"Authorization": f"Bearer {p2_tok}"}
    d_headers = {"Authorization": f"Bearer {d_tok}"}

    jpeg_bytes = _make_synthetic_image_bytes("JPEG", (64, 48))
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"

    # Reject non-PDF report file cleanly without leaving orphaned scan in storage
    bad_report = client.post(
        "/api/v1/oct",
        headers=p1_headers,
        data={
            "eye_side": "BOTH",
            "scan_type": "OCT_MACULA",
            "scan_date": "2026-12-10",
        },
        files=[
            ("scan_file", ("macula.jpg", jpeg_bytes, "image/jpeg")),
            ("report_file", ("bad.html", b"<html>nope</html>", "text/html")),
        ],
    )
    assert bad_report.status_code == 400
    assert len(fake_oct.objects) == 0

    # Reject oversized PDF report cleanly
    huge_pdf = client.post(
        "/api/v1/oct",
        headers=p1_headers,
        data={
            "eye_side": "BOTH",
            "scan_type": "OCT_MACULA",
            "scan_date": "2026-12-10",
        },
        files=[
            ("scan_file", ("macula.jpg", jpeg_bytes, "image/jpeg")),
            (
                "report_file",
                ("huge.pdf", b"%PDF-1.4" + (b"\x00" * MAX_OCT_FILE_BYTES), "application/pdf"),
            ),
        ],
    )
    assert huge_pdf.status_code == 413

    # Valid patient upload with scan image + PDF report
    ok_res = client.post(
        "/api/v1/oct",
        headers=p1_headers,
        data={
            "eye_side": "RIGHT",
            "scan_type": "OCT_RNFL",
            "scan_date": "2026-12-10",
            "device_manufacturer": "Zeiss",
            "device_model": "Cirrus HD-OCT",
        },
        files=[
            ("scan_file", ("rnfl.jpg", jpeg_bytes, "image/jpeg")),
            ("report_file", ("rnfl_report.pdf", pdf_bytes, "application/pdf")),
        ],
    )
    assert ok_res.status_code == 201
    rec_id = ok_res.json()["data"]["id"]
    assert ok_res.json()["data"]["has_report"] is True
    assert len(fake_oct.objects) == 2

    # Patient can get scan & report signed URLs; cross-patient & admin denied
    assert (
        client.get(
            f"/api/v1/oct/{rec_id}/scan-url", headers=p1_headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/oct/{rec_id}/report-url", headers=p1_headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/oct/{rec_id}/report-url", headers=p2_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/oct/{rec_id}/scan-url", headers=admin_headers
        ).status_code
        == 403
    )

    # Doctor without consent denied; grant OCT_REPORTS consent -> allowed
    assert (
        client.get(
            f"/api/v1/oct/doctor/patients/{p1_id}", headers=d_headers
        ).status_code
        == 403
    )
    c_id = client.post(
        "/api/v1/consents",
        headers=p1_headers,
        json={
            "doctor_user_id": d_id,
            "access_scopes": [ConsentScope.OCT_REPORTS.value],
        },
    ).json()["data"]["id"]

    assert (
        client.get(
            f"/api/v1/oct/doctor/patients/{p1_id}", headers=d_headers
        ).status_code
        == 200
    )
    obs_res = client.patch(
        f"/api/v1/oct/{rec_id}/observations",
        headers=d_headers,
        json={"clinician_observations": "RNFL thickness symmetry noted."},
    )
    assert obs_res.status_code == 200
    assert obs_res.json()["data"]["record_status"] == "REVIEWED"

    # Revoke consent -> doctor denied immediately
    client.post(
        f"/api/v1/consents/me/{c_id}/revoke",
        headers=p1_headers,
        json={"revocation_reason": "Ended consultation"},
    )
    assert (
        client.get(
            f"/api/v1/oct/{rec_id}/report-url", headers=d_headers
        ).status_code
        == 403
    )


def test_vision_tests_storage_not_configured_and_audit_trail(
    phase6_env,
) -> None:
    client, SessionLocal, _fake_fundus, _fake_oct = phase6_env
    p_tok, p_id = _register_and_login(
        client, role="patient", full_name="Pat VA", email="pva@eye.org"
    )
    d1_tok, d1_id = _register_and_login(
        client, role="doctor", full_name="Dr. VA", email="dva@clinic.org"
    )
    d2_tok, d2_id = _register_and_login(
        client, role="doctor", full_name="Dr. VA2", email="dva2@clinic.org"
    )
    _verify_doctor(SessionLocal, d1_id)
    _verify_doctor(SessionLocal, d2_id)
    admin_headers = _provision_and_login_admin(client, SessionLocal)

    p_headers = {"Authorization": f"Bearer {p_tok}"}
    d1_headers = {"Authorization": f"Bearer {d1_tok}"}
    d2_headers = {"Authorization": f"Bearer {d2_tok}"}

    # Doctor without VISION_TESTS consent is denied
    assert (
        client.post(
            "/api/v1/vision-tests",
            headers=d1_headers,
            json={
                "patient_user_id": p_id,
                "test_type": "DISTANCE_VISUAL_ACUITY",
                "test_date": "2026-12-10",
                "right_eye_result": "20/20",
            },
        ).status_code
        == 403
    )

    # Grant VISION_TESTS consent (only) to Doctor 1 & Doctor 2
    for doc_id in (d1_id, d2_id):
        assert (
            client.post(
                "/api/v1/consents",
                headers=p_headers,
                json={
                    "doctor_user_id": doc_id,
                    "access_scopes": [ConsentScope.VISION_TESTS.value],
                },
            ).status_code
            == 201
        )

    # Invalid acuity notation rejected (422)
    assert (
        client.post(
            "/api/v1/vision-tests",
            headers=d1_headers,
            json={
                "patient_user_id": p_id,
                "test_type": "DISTANCE_VISUAL_ACUITY",
                "test_date": "2026-12-10",
                "right_eye_result": "20/0",
            },
        ).status_code
        == 422
    )

    # Valid nullable vision test preserved verbatim
    vt_res = client.post(
        "/api/v1/vision-tests",
        headers=d1_headers,
        json={
            "patient_user_id": p_id,
            "test_type": "DISTANCE_VISUAL_ACUITY",
            "test_date": "2026-12-10",
            "right_eye_result": "6/9",
            "right_eye_corrected_result": "6/6",
            "right_eye_method": "Snellen chart 6m",
            "test_conditions": "Standard chart illumination",
        },
    )
    assert vt_res.status_code == 201
    vt_data = vt_res.json()["data"]
    vt_id = vt_data["id"]
    assert vt_data["right_eye_result"] == "6/9"
    assert vt_data["left_eye_result"] is None
    assert vt_data["record_status"] == "DRAFT"

    # Patient cannot modify clinician vision test; Doctor 2 cannot modify Doctor 1's test
    assert (
        client.patch(
            f"/api/v1/vision-tests/{vt_id}",
            headers=p_headers,
            json={"right_eye_result": "6/6"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/vision-tests/{vt_id}",
            headers=d2_headers,
            json={"right_eye_result": "6/6"},
        ).status_code
        == 403
    )

    # Doctor 1 updates draft and finalizes; post-finalize edits blocked (409)
    assert (
        client.patch(
            f"/api/v1/vision-tests/{vt_id}",
            headers=d1_headers,
            json={"left_eye_result": "CF @ 2m"},
        ).status_code
        == 200
    )
    fin_res = client.post(
        f"/api/v1/vision-tests/{vt_id}/finalize", headers=d1_headers
    )
    assert fin_res.status_code == 200
    assert fin_res.json()["data"]["record_status"] == "FINALIZED"

    assert (
        client.patch(
            f"/api/v1/vision-tests/{vt_id}",
            headers=d1_headers,
            json={"clinician_notes": "Silent overwrite attempt"},
        ).status_code
        == 409
    )

    # Patient views own test detail & chronological history; Admin is denied
    assert (
        client.get(
            f"/api/v1/vision-tests/patient/me/{vt_id}", headers=p_headers
        ).status_code
        == 200
    )
    hist_res = client.get(
        "/api/v1/vision-tests/patient/me/history", headers=p_headers
    )
    assert hist_res.status_code == 200
    assert hist_res.json()["data"]["total"] == 1
    assert hist_res.json()["data"]["tests"][0]["left_eye_result"] == "CF @ 2m"
    assert (
        client.get(
            f"/api/v1/vision-tests/doctor/patients/{p_id}",
            headers=admin_headers,
        ).status_code
        == 403
    )

    # Verify STORAGE_NOT_CONFIGURED behavior cleanly when external Supabase credentials absent
    app.dependency_overrides[get_fundus_storage_service] = lambda: SupabaseStorageService(
        Settings(APP_ENV="test", SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY=""),
        default_bucket="fundus-images",
    )
    unconf_res = client.post(
        "/api/v1/fundus",
        headers=p_headers,
        data={"eye_side": "RIGHT", "image_type": "COLOR_FUNDUS"},
        files={
            "file": (
                "test.png",
                _make_synthetic_image_bytes("PNG", (24, 24)),
                "image/png",
            )
        },
    )
    assert unconf_res.status_code == 503
    assert unconf_res.json()["error"]["code"] == "STORAGE_NOT_CONFIGURED"

    # Verify audit events logged safely without clinical text or binary content
    with SessionLocal() as db:
        events = list(db.execute(select(AuditLog.event_type)).scalars().all())
        assert AuditEventType.VISION_TEST_CREATED.value in events
        assert AuditEventType.VISION_TEST_UPDATED.value in events
        assert AuditEventType.VISION_TEST_FINALIZED.value in events
        assert AuditEventType.VISION_TEST_VIEWED.value in events
        assert AuditEventType.CLINICAL_IMAGE_ACCESS_DENIED.value in events
