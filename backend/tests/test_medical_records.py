from datetime import datetime, timedelta, timezone
from typing import Generator
from uuid import UUID

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import login_rate_limiter
from app.main import app
from app.models import (
    AccountStatus,
    AuditEventType,
    AuditLog,
    Base,
    ConsentScope,
    ConsentStatus,
    DoctorVerificationStatus,
    PatientConsent,
    User,
)


@pytest.fixture()
def phase5_env(
    tmp_path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    db_file = tmp_path / "test_phase5.db"
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JWT_SECRET_KEY="phase5-isolated-test-signing-key-32-bytes-min",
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

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    login_rate_limiter.clear()

    with TestClient(app) as client:
        yield client, TestingSessionLocal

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


def _verify_doctor_in_db(SessionLocal: sessionmaker[Session], doctor_id: str) -> None:
    with SessionLocal() as db:
        doctor = db.get(User, UUID(doctor_id))
        assert doctor is not None and doctor.doctor_auth_profile is not None
        doctor.doctor_auth_profile.verification_status = (
            DoctorVerificationStatus.VERIFIED.value
        )
        db.commit()


def test_patient_eye_history_crud_ownership_and_isolation(phase5_env) -> None:
    client, _SessionLocal = phase5_env
    p1_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat One", email="p1@eye.org"
    )
    p2_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat Two", email="p2@eye.org"
    )
    d1_tok, _ = _register_and_login(
        client, role="doctor", full_name="Dr. Eye", email="d1@clinic.org"
    )

    p1_headers = {"Authorization": f"Bearer {p1_tok}"}
    p2_headers = {"Authorization": f"Bearer {p2_tok}"}
    d1_headers = {"Authorization": f"Bearer {d1_tok}"}

    # Unauthenticated access rejected
    assert client.get("/api/v1/medical-records/patient/history").status_code == 401

    # Doctor cannot call patient-only history endpoint
    assert (
        client.get(
            "/api/v1/medical-records/patient/history", headers=d1_headers
        ).status_code
        == 403
    )

    # Not yet created -> 404
    assert (
        client.get(
            "/api/v1/medical-records/patient/history", headers=p1_headers
        ).status_code
        == 404
    )

    # Patient 1 creates self-reported eye history
    create_res = client.post(
        "/api/v1/medical-records/patient/history",
        headers=p1_headers,
        json={
            "past_eye_conditions": "Mild myopia",
            "known_allergies": "Sulfa drops",
            "glasses_usage": "Distance lenses daily",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()["data"]
    assert created["information_source"] == "PATIENT_REPORTED"
    assert created["past_eye_conditions"] == "Mild myopia"

    # Duplicate POST rejected
    dup_res = client.post(
        "/api/v1/medical-records/patient/history",
        headers=p1_headers,
        json={"past_eye_conditions": "Duplicate"},
    )
    assert dup_res.status_code == 409

    # Patient 1 updates own history
    patch_res = client.patch(
        "/api/v1/medical-records/patient/history",
        headers=p1_headers,
        json={"contact_lens_usage": "Occasional weekend wear"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["contact_lens_usage"] == "Occasional weekend wear"
    assert patch_res.json()["data"]["past_eye_conditions"] == "Mild myopia"

    # Patient 2 cannot see Patient 1's history
    p2_get = client.get(
        "/api/v1/medical-records/patient/history", headers=p2_headers
    )
    assert p2_get.status_code == 404


def test_doctor_authorization_and_consent_enforcement(phase5_env) -> None:
    client, SessionLocal = phase5_env
    p_tok, p_id = _register_and_login(
        client, role="patient", full_name="Alice Patient", email="alice@eye.org"
    )
    d_unverified_tok, _ = _register_and_login(
        client, role="doctor", full_name="Dr. Pending", email="pending@clinic.org"
    )
    d_verified_tok, d_verified_id = _register_and_login(
        client, role="doctor", full_name="Dr. Verified", email="verified@clinic.org"
    )
    _verify_doctor_in_db(SessionLocal, d_verified_id)

    p_headers = {"Authorization": f"Bearer {p_tok}"}
    unverified_headers = {"Authorization": f"Bearer {d_unverified_tok}"}
    verified_headers = {"Authorization": f"Bearer {d_verified_tok}"}

    # 1. Unverified doctor denied from patient list & overview
    assert (
        client.get(
            "/api/v1/medical-records/doctor/patients", headers=unverified_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/medical-records/doctor/patients/{p_id}",
            headers=unverified_headers,
        ).status_code
        == 403
    )

    # 2. Verified doctor without consent is denied
    assert (
        client.get(
            f"/api/v1/medical-records/doctor/patients/{p_id}",
            headers=verified_headers,
        ).status_code
        == 403
    )

    # 3. Consent with wrong scope (FUNDUS_IMAGES only, missing EYE_MEDICAL_RECORDS) denied
    consent_wrong_scope = client.post(
        "/api/v1/consents",
        headers=p_headers,
        json={
            "doctor_user_id": d_verified_id,
            "access_scopes": [ConsentScope.FUNDUS_IMAGES.value],
            "purpose": "Retinal screening only",
        },
    )
    assert consent_wrong_scope.status_code == 201
    wrong_scope_id = consent_wrong_scope.json()["data"]["id"]

    assert (
        client.get(
            f"/api/v1/medical-records/doctor/patients/{p_id}",
            headers=verified_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/medical-records/doctor/encounters",
            headers=verified_headers,
            json={
                "patient_user_id": p_id,
                "encounter_type": "INITIAL_CONSULTATION",
                "visit_date": "2026-12-10",
                "chief_complaint": "Blurred vision",
            },
        ).status_code
        == 403
    )

    # Revoke wrong-scope consent and grant EYE_MEDICAL_RECORDS consent
    assert (
        client.post(
            f"/api/v1/consents/me/{wrong_scope_id}/revoke",
            headers=p_headers,
            json={"revocation_reason": "Replacing scope"},
        ).status_code
        == 200
    )

    grant_valid = client.post(
        "/api/v1/consents",
        headers=p_headers,
        json={
            "doctor_user_id": d_verified_id,
            "access_scopes": [ConsentScope.EYE_MEDICAL_RECORDS.value],
            "purpose": "Ophthalmology consultation",
        },
    )
    assert grant_valid.status_code == 201
    valid_consent_id = grant_valid.json()["data"]["id"]

    # 4. Verified doctor WITH valid consent can list & view patient
    pts_res = client.get(
        "/api/v1/medical-records/doctor/patients", headers=verified_headers
    )
    assert pts_res.status_code == 200
    assert pts_res.json()["data"]["total"] == 1

    overview_res = client.get(
        f"/api/v1/medical-records/doctor/patients/{p_id}", headers=verified_headers
    )
    assert overview_res.status_code == 200

    # 5. Expired consent is denied
    with SessionLocal() as db:
        consent_row = db.get(PatientConsent, UUID(valid_consent_id))
        assert consent_row is not None
        consent_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

    assert (
        client.get(
            f"/api/v1/medical-records/doctor/patients/{p_id}", headers=verified_headers
        ).status_code
        == 403
    )

    # Re-grant consent, then test suspended doctor denial
    grant_2 = client.post(
        "/api/v1/consents",
        headers=p_headers,
        json={
            "doctor_user_id": d_verified_id,
            "access_scopes": [ConsentScope.EYE_MEDICAL_RECORDS.value],
        },
    )
    assert grant_2.status_code == 201
    consent_2_id = grant_2.json()["data"]["id"]

    # Revoke consent -> immediate denial
    assert (
        client.post(
            f"/api/v1/consents/me/{consent_2_id}/revoke",
            headers=p_headers,
            json={"revocation_reason": "Switching clinician"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/medical-records/doctor/patients/{p_id}", headers=verified_headers
        ).status_code
        == 403
    )

    # Suspended doctor denied even on auth endpoints -> 403
    with SessionLocal() as db:
        doc_row = db.get(User, UUID(d_verified_id))
        assert doc_row is not None
        doc_row.account_status = AccountStatus.SUSPENDED.value
        db.commit()

    assert (
        client.get(
            "/api/v1/medical-records/doctor/patients", headers=verified_headers
        ).status_code
        == 403
    )


def test_encounter_lifecycle_versioning_admin_isolation_and_audit_logs(
    phase5_env,
) -> None:
    client, SessionLocal = phase5_env
    from app.cli.create_admin import create_admin_account

    p1_tok, p1_id = _register_and_login(
        client, role="patient", full_name="Pat One", email="pat1@eye.org"
    )
    p2_tok, _ = _register_and_login(
        client, role="patient", full_name="Pat Two", email="pat2@eye.org"
    )
    d1_tok, d1_id = _register_and_login(
        client, role="doctor", full_name="Dr. Primary", email="d1@eye.org"
    )
    d2_tok, d2_id = _register_and_login(
        client, role="doctor", full_name="Dr. Secondary", email="d2@eye.org"
    )
    _verify_doctor_in_db(SessionLocal, d1_id)
    _verify_doctor_in_db(SessionLocal, d2_id)

    with SessionLocal() as db:
        create_admin_account(
            db,
            email="admin@eye.org",
            full_name="Clinic Admin",
            password="AdminStrongPass123!",
        )
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@eye.org", "password": "AdminStrongPass123!"},
    )
    admin_headers = {
        "Authorization": f"Bearer {admin_login.json()['data']['access_token']}"
    }
    p1_headers = {"Authorization": f"Bearer {p1_tok}"}
    p2_headers = {"Authorization": f"Bearer {p2_tok}"}
    d1_headers = {"Authorization": f"Bearer {d1_tok}"}
    d2_headers = {"Authorization": f"Bearer {d2_tok}"}

    # Patient grants consent to both verified doctors for testing cross-doctor protection
    for doc_id in (d1_id, d2_id):
        res = client.post(
            "/api/v1/consents",
            headers=p1_headers,
            json={
                "doctor_user_id": doc_id,
                "access_scopes": [ConsentScope.EYE_MEDICAL_RECORDS.value],
            },
        )
        assert res.status_code == 201

    # Patient history created so audit & overview are populated
    client.post(
        "/api/v1/medical-records/patient/history",
        headers=p1_headers,
        json={"past_eye_conditions": "Astigmatism"},
    )

    # Doctor 1 creates draft encounter
    create_enc = client.post(
        "/api/v1/medical-records/doctor/encounters",
        headers=d1_headers,
        json={
            "patient_user_id": p1_id,
            "encounter_type": "INITIAL_CONSULTATION",
            "visit_date": "2026-12-10",
            "chief_complaint": "Elevated eye pressure screening",
            "symptoms_duration": "2 weeks",
            "clinical_notes": "Initial slit lamp evaluation",
        },
    )
    assert create_enc.status_code == 201
    encounter_id = create_enc.json()["data"]["id"]
    assert create_enc.json()["data"]["encounter_status"] == "DRAFT"

    # Doctor 1 updates draft
    upd_draft = client.patch(
        f"/api/v1/medical-records/doctor/encounters/{encounter_id}",
        headers=d1_headers,
        json={"assessment": "Suspected ocular hypertension"},
    )
    assert upd_draft.status_code == 200
    assert upd_draft.json()["data"]["assessment"] == "Suspected ocular hypertension"

    # Invalid IOP measurement rejected (422)
    bad_exam = client.post(
        f"/api/v1/medical-records/doctor/encounters/{encounter_id}/examination",
        headers=d1_headers,
        json={
            "examination_date": "2026-12-10",
            "intraocular_pressure_right": 150.0,
        },
    )
    assert bad_exam.status_code == 422

    # Valid nullable eye examination (left measurements omitted -> remain null)
    good_exam = client.post(
        f"/api/v1/medical-records/doctor/encounters/{encounter_id}/examination",
        headers=d1_headers,
        json={
            "examination_date": "2026-12-10",
            "visual_acuity_right": "20/25",
            "intraocular_pressure_right": 23.5,
            "anterior_segment_findings": "Deep quiet anterior chamber",
        },
    )
    assert good_exam.status_code == 201
    exam_data = good_exam.json()["data"]
    assert exam_data["intraocular_pressure_right"] == 23.5
    assert exam_data["intraocular_pressure_left"] is None
    assert exam_data["visual_acuity_left"] is None

    # Record clinician diagnosis
    dx_res = client.post(
        f"/api/v1/medical-records/doctor/encounters/{encounter_id}/diagnoses",
        headers=d1_headers,
        json={
            "condition_name": "Ocular Hypertension",
            "affected_eye": "RIGHT",
            "diagnosis_type": "SUSPECTED",
            "clinical_status": "UNDER_OBSERVATION",
            "clinical_description": "IOP slightly elevated in OD; repeat check advised.",
        },
    )
    assert dx_res.status_code == 201

    # Another doctor (even with consent) cannot modify Doctor 1's draft
    assert (
        client.patch(
            f"/api/v1/medical-records/doctor/encounters/{encounter_id}",
            headers=d2_headers,
            json={"clinical_notes": "Tampering"},
        ).status_code
        == 403
    )

    # Finalize encounter -> creates Version 1
    fin_res = client.post(
        f"/api/v1/medical-records/doctor/encounters/{encounter_id}/finalize",
        headers=d1_headers,
        json={"finalization_note": "Confirmed clinical note"},
    )
    assert fin_res.status_code == 200
    assert fin_res.json()["data"]["encounter_status"] == "FINALIZED"
    assert len(fin_res.json()["data"]["versions"]) == 1
    assert fin_res.json()["data"]["versions"][0]["version_number"] == 1

    # Silent overwrite on finalized encounter blocked (409)
    assert (
        client.patch(
            f"/api/v1/medical-records/doctor/encounters/{encounter_id}",
            headers=d1_headers,
            json={"clinical_notes": "Silent edit"},
        ).status_code
        == 409
    )

    # Adding new exam/diagnosis directly to finalized encounter blocked (409)
    assert (
        client.post(
            f"/api/v1/medical-records/doctor/encounters/{encounter_id}/diagnoses",
            headers=d1_headers,
            json={
                "condition_name": "Myopia",
                "affected_eye": "BOTH",
                "diagnosis_type": "CONFIRMED",
                "clinical_status": "ACTIVE",
            },
        ).status_code
        == 409
    )

    # Doctor 2 cannot amend Doctor 1's finalized encounter
    assert (
        client.post(
            f"/api/v1/medical-records/doctor/encounters/{encounter_id}/amend",
            headers=d2_headers,
            json={
                "change_reason": "Unauthorized modification",
                "assessment": "Overwritten assessment",
            },
        ).status_code
        == 403
    )

    # Amendment without valid change_reason fails (422)
    assert (
        client.post(
            f"/api/v1/medical-records/doctor/encounters/{encounter_id}/amend",
            headers=d1_headers,
            json={"change_reason": "no", "assessment": "Updated"},
        ).status_code
        == 422
    )

    # Valid amendment preserves Version 1 and adds Version 2
    amend_res = client.post(
        f"/api/v1/medical-records/doctor/encounters/{encounter_id}/amend",
        headers=d1_headers,
        json={
            "change_reason": "Updated follow-up recommendation after repeat pachymetry review",
            "follow_up_recommendation": "Return in 4 weeks for repeat IOP and OCT RNFL baseline.",
        },
    )
    assert amend_res.status_code == 200
    amended_data = amend_res.json()["data"]
    assert amended_data["encounter_status"] == "AMENDED"
    assert len(amended_data["versions"]) == 2
    assert amended_data["versions"][0]["version_number"] == 2
    assert amended_data["versions"][1]["version_number"] == 1
    assert (
        amended_data["versions"][1]["snapshot_data"]["follow_up_recommendation"] is None
    )

    # Patient views encounters, timeline, exams, diagnoses, and versions
    tl_res = client.get(
        "/api/v1/medical-records/patient/timeline", headers=p1_headers
    )
    assert tl_res.status_code == 200
    assert tl_res.json()["data"]["total"] == 1
    assert tl_res.json()["data"]["entries"][0]["encounter_status"] == "AMENDED"

    p1_detail = client.get(
        f"/api/v1/medical-records/patient/encounters/{encounter_id}",
        headers=p1_headers,
    )
    assert p1_detail.status_code == 200

    assert (
        client.get(
            f"/api/v1/medical-records/encounters/{encounter_id}/examination",
            headers=p1_headers,
        ).json()["data"]["total"]
        == 1
    )
    assert (
        client.get(
            f"/api/v1/medical-records/encounters/{encounter_id}/diagnoses",
            headers=p1_headers,
        ).json()["data"]["total"]
        == 1
    )
    assert (
        client.get(
            f"/api/v1/medical-records/encounters/{encounter_id}/versions",
            headers=p1_headers,
        ).json()["data"]["total"]
        == 2
    )

    # Cross-patient access denied (403)
    assert (
        client.get(
            f"/api/v1/medical-records/patient/encounters/{encounter_id}",
            headers=p2_headers,
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/medical-records/encounters/{encounter_id}/versions",
            headers=p2_headers,
        ).status_code
        == 403
    )

    # Admin does NOT receive clinical record bypass (403)
    for admin_denied_url in (
        f"/api/v1/medical-records/encounters/{encounter_id}/examination",
        f"/api/v1/medical-records/encounters/{encounter_id}/diagnoses",
        f"/api/v1/medical-records/encounters/{encounter_id}/versions",
        f"/api/v1/medical-records/doctor/patients/{p1_id}",
    ):
        assert (
            client.get(admin_denied_url, headers=admin_headers).status_code == 403
        )

    # Verify audit trail captured Phase 5 events cleanly without clinical text leaks
    with SessionLocal() as db:
        events = list(db.execute(select(AuditLog.event_type)).scalars().all())
        assert AuditEventType.PATIENT_HISTORY_CREATED.value in events
        assert AuditEventType.MEDICAL_ENCOUNTER_CREATED.value in events
        assert AuditEventType.MEDICAL_ENCOUNTER_UPDATED.value in events
        assert AuditEventType.EYE_EXAMINATION_CREATED.value in events
        assert AuditEventType.DIAGNOSIS_RECORDED.value in events
        assert AuditEventType.MEDICAL_ENCOUNTER_FINALIZED.value in events
        assert AuditEventType.MEDICAL_ENCOUNTER_AMENDED.value in events
        assert AuditEventType.MEDICAL_RECORD_VIEWED.value in events
        assert AuditEventType.MEDICAL_RECORD_ACCESS_DENIED.value in events

        logs = list(db.execute(select(AuditLog)).scalars().all())
        for log in logs:
            meta_str = str(log.metadata_json or {})
            assert "Elevated eye pressure screening" not in meta_str
            assert "Suspected ocular hypertension" not in meta_str
