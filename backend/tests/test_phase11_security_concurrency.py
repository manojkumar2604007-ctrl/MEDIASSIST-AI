from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.ai.memory_manager import ModelMemoryManager
from app.core.config import Settings, get_settings
from app.core.database import get_engine, get_session_factory, reset_database_state
from app.core.rate_limit import login_rate_limiter
from app.core.security import hash_password
from app.main import app
from app.models import (
    Appointment,
    AppointmentStatus,
    AppointmentType,
    Base,
    DoctorAuthProfile,
    DoctorVerificationStatus,
    User,
    UserRole,
)
from app.models.user import AccountStatus
from app.services.appointment_service import appointment_booking_rate_limiter


def _setup_env(tmp_path: Path, monkeypatch, name: str = "p11.db"):
    db_file = tmp_path / name
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv(
        "JWT_SECRET_KEY", "phase11-security-audit-jwt-secret-min-32-chars"
    )
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3000")
    monkeypatch.setenv("APP_TIMEZONE", "Asia/Kolkata")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    get_settings.cache_clear()
    reset_database_state()
    login_rate_limiter.clear()
    appointment_booking_rate_limiter.clear()

    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    return engine


def _register_and_login(
    client: TestClient, *, role: str, full_name: str, email: str
) -> tuple[str, str]:
    pw = "StrongPass!2026"
    r = client.post(
        f"/api/v1/auth/register/{role}",
        json={
            "full_name": full_name,
            "email": email,
            "password": pw,
            "confirm_password": pw,
        },
    )
    assert r.status_code == 201, r.text
    uid = r.json()["data"]["user"]["id"]
    l = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert l.status_code == 200, l.text
    return uid, l.json()["data"]["access_token"]


def _verify_doctor(doctor_user_id: str) -> None:
    with get_session_factory()() as db:
        prof = db.execute(
            select(DoctorAuthProfile).where(
                DoctorAuthProfile.user_id == UUID(doctor_user_id)
            )
        ).scalar_one()
        prof.verification_status = DoctorVerificationStatus.VERIFIED.value
        db.commit()


def _create_admin(client: TestClient, email: str) -> str:
    pw = "AdminPassword!2026"
    with get_session_factory()() as db:
        db.add(
            User(
                email=email.lower(),
                password_hash=hash_password(pw),
                full_name="Security Audit Admin",
                role=UserRole.ADMIN.value,
                account_status=AccountStatus.ACTIVE.value,
                is_active=True,
            )
        )
        db.commit()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert res.status_code == 200
    return res.json()["data"]["access_token"]


def test_jwt_issuer_audience_headers_rate_limit_spoofing_and_admin_isolation(
    tmp_path: Path,
    monkeypatch,
) -> None:
    engine = _setup_env(tmp_path, monkeypatch, "p11_sec.db")
    client = TestClient(app)
    try:
        uid, token = _register_and_login(
            client, role="patient", full_name="Sec Patient", email="p11.pat@example.com"
        )
        admin_token = _create_admin(client, "p11.admin@example.com")
        settings = get_settings()

        # 1. Security response headers applied on API endpoints
        h_res = client.get("/api/v1/health")
        assert h_res.status_code == 200
        assert h_res.headers.get("x-content-type-options") == "nosniff"
        assert h_res.headers.get("x-frame-options") == "DENY"
        assert "no-store" in (h_res.headers.get("cache-control") or "")

        # 2. Wrong JWT issuer / audience rejected even with valid signing secret
        bad_iss = jwt.encode(
            {
                "sub": uid,
                "role": "patient",
                "type": "access",
                "iss": "evil-issuer",
                "aud": settings.JWT_AUDIENCE,
                "iat": int(datetime.now(timezone.utc).timestamp()),
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
                "jti": "j1",
            },
            settings.jwt_signing_key,
            algorithm=settings.JWT_ALGORITHM,
        )
        assert (
            client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_iss}"}
            ).status_code
            == 401
        )

        bad_aud = jwt.encode(
            {
                "sub": uid,
                "role": "patient",
                "type": "access",
                "iss": settings.JWT_ISSUER,
                "aud": "wrong-audience",
                "iat": int(datetime.now(timezone.utc).timestamp()),
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
                "jti": "j2",
            },
            settings.jwt_signing_key,
            algorithm=settings.JWT_ALGORITHM,
        )
        assert (
            client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_aud}"}
            ).status_code
            == 401
        )

        # 3. Spoofing X-Forwarded-For headers cannot bypass login brute-force lockout
        for i in range(settings.LOGIN_RATE_LIMIT_ATTEMPTS + 1):
            attempt = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": f"10.0.0.{i + 1}"},
                json={"email": "p11.pat@example.com", "password": "WrongPassword!99"},
            )
            if i < settings.LOGIN_RATE_LIMIT_ATTEMPTS:
                assert attempt.status_code == 401
            else:
                assert attempt.status_code == 429

        # 4. Admin denied clinical/AI modules consistently (403)
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        assert client.get("/api/v1/medical-records/patient/history", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/fundus/patient/me", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/oct/patient/me", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/vision-tests/patient/me", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/documents/patient/me", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/ai/conversations", headers=admin_headers).status_code == 403
        assert client.get("/api/v1/fundus-ai/patient/me/history", headers=admin_headers).status_code == 403

        # 5. ModelMemoryManager exclusive eviction calls peer unload hook safely
        mm = ModelMemoryManager()
        evicted: list[str] = []
        mm.register("slot_a", lambda: evicted.append("slot_a"))
        mm.register("slot_b", lambda: evicted.append("slot_b"))
        mm.before_load(
            "slot_b",
            Settings(APP_ENV="test", AI_EXCLUSIVE_LOCAL_MODEL_MEMORY=True),
        )
        assert evicted == ["slot_a"]
    finally:
        engine.dispose()
        get_settings.cache_clear()
        reset_database_state()


def test_appointment_overlap_concurrency_scenarios_sqlite(
    tmp_path: Path,
    monkeypatch,
) -> None:
    engine = _setup_env(tmp_path, monkeypatch, "p11_appt_conc.db")
    client = TestClient(app)
    try:
        _, pat_a_token = _register_and_login(
            client, role="patient", full_name="Conc Pat A", email="p11.ca@example.com"
        )
        _, pat_b_token = _register_and_login(
            client, role="patient", full_name="Conc Pat B", email="p11.cb@example.com"
        )
        doc_id, doc_token = _register_and_login(
            client, role="doctor", full_name="Dr. Conc", email="p11.cd@example.com"
        )
        _verify_doctor(doc_id)

        target_date = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=4)
        avail = client.post(
            "/api/v1/appointments/availability",
            headers={"Authorization": f"Bearer {doc_token}"},
            json={
                "weekday": target_date.weekday(),
                "start_time": "10:00:00",
                "end_time": "12:00:00",
                "slot_duration_minutes": 30,
            },
        )
        assert avail.status_code == 201
        avail_id = avail.json()["data"]["id"]

        slots = client.get(
            f"/api/v1/appointments/doctors/{doc_id}/slots",
            params={"start_date": target_date.isoformat(), "end_date": target_date.isoformat()},
            headers={"Authorization": f"Bearer {pat_a_token}"},
        ).json()["data"]["slots"]
        slot_10_00 = slots[0]["start_datetime"]
        slot_10_30 = slots[1]["start_datetime"]
        slot_11_00 = slots[2]["start_datetime"]

        # Scenario 1: Two concurrent requests for the same slot -> exactly one succeeds (201), one blocked (409)
        def _book(tok: str, start_iso: str) -> int:
            return client.post(
                "/api/v1/appointments",
                headers={"Authorization": f"Bearer {tok}"},
                json={
                    "doctor_user_id": doc_id,
                    "start_datetime": start_iso,
                    "appointment_type": "INITIAL_CONSULTATION",
                    "appointment_reason": "Concurrent booking test",
                },
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_book, pat_a_token, slot_10_00)
            f2 = pool.submit(_book, pat_b_token, slot_10_00)
            codes = sorted([f1.result(), f2.result()])
        assert codes == [201, 409]

        # Identify whichever patient booked 10:00 and test pagination
        pat_a_list = client.get(
            "/api/v1/appointments/patient/me",
            params={"limit": 1, "offset": 0},
            headers={"Authorization": f"Bearer {pat_a_token}"},
        )
        assert pat_a_list.status_code == 200
        doc_pending = client.get(
            "/api/v1/appointments/doctor/me/pending",
            headers={"Authorization": f"Bearer {doc_token}"},
        ).json()["data"]["appointments"]
        assert len(doc_pending) == 1
        appt_1_id = doc_pending[0]["id"]
        owner_token = (
            pat_a_token
            if doc_pending[0]["patient_name"] == "Conc Pat A"
            else pat_b_token
        )

        # Scenario 2: Doctor updates slot duration 30 -> 15 min -> trying to book 10:15-10:30 (different start time!) overlaps 10:00-10:30 and is rejected!
        client.patch(
            f"/api/v1/appointments/availability/{avail_id}",
            headers={"Authorization": f"Bearer {doc_token}"},
            json={"slot_duration_minutes": 15},
        )
        slots_15 = client.get(
            f"/api/v1/appointments/doctors/{doc_id}/slots",
            params={"start_date": target_date.isoformat(), "end_date": target_date.isoformat()},
            headers={"Authorization": f"Bearer {pat_a_token}"},
        ).json()["data"]["slots"]
        assert all(s["local_start_time"] not in {"10:00", "10:15"} for s in slots_15)
        overlap_10_15 = datetime.combine(
            target_date,
            datetime.strptime("10:15", "%H:%M").time(),
            tzinfo=ZoneInfo("Asia/Kolkata"),
        ).astimezone(timezone.utc).isoformat()
        assert _book(pat_b_token, overlap_10_15) == 409

        # Scenario 3: Two simultaneous doctor confirmations -> one 200, one 409
        with ThreadPoolExecutor(max_workers=2) as pool:
            c1 = pool.submit(
                lambda: client.post(
                    f"/api/v1/appointments/{appt_1_id}/confirm",
                    headers={"Authorization": f"Bearer {doc_token}"},
                ).status_code
            )
            c2 = pool.submit(
                lambda: client.post(
                    f"/api/v1/appointments/{appt_1_id}/confirm",
                    headers={"Authorization": f"Bearer {doc_token}"},
                ).status_code
            )
            conf_codes = sorted([c1.result(), c2.result()])
        assert conf_codes == [200, 409]

        # Scenario 4: Two simultaneous reschedule approvals -> one 200, one 409
        resched = client.post(
            f"/api/v1/appointments/{appt_1_id}/reschedule",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"proposed_start_datetime": slot_11_00, "reason": "Move slot"},
        )
        assert resched.status_code == 200
        req_id = resched.json()["data"]["reschedule_requests"][0]["id"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            a1 = pool.submit(
                lambda: client.post(
                    f"/api/v1/appointments/reschedule-requests/{req_id}/approve",
                    headers={"Authorization": f"Bearer {doc_token}"},
                ).status_code
            )
            a2 = pool.submit(
                lambda: client.post(
                    f"/api/v1/appointments/reschedule-requests/{req_id}/approve",
                    headers={"Authorization": f"Bearer {doc_token}"},
                ).status_code
            )
            app_codes = sorted([a1.result(), a2.result()])
        assert app_codes == [200, 409]

        # Scenario 5: Cancellation releases freed slot_11_00 for immediate new booking
        cancel = client.post(
            f"/api/v1/appointments/{appt_1_id}/cancel",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"cancellation_reason": "Cannot attend"},
        )
        assert cancel.status_code == 200
        rebook_after_cancel = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {pat_b_token}"},
            json={
                "doctor_user_id": doc_id,
                "start_datetime": slot_11_00,
                "appointment_type": "FOLLOW_UP",
                "appointment_reason": "Rebook cancelled slot",
            },
        )
        assert rebook_after_cancel.status_code == 201
        appt_2_id = rebook_after_cancel.json()["data"]["id"]

        # Scenario 6: Rejection releases slot_11_00 for immediate new booking
        rej = client.post(
            f"/api/v1/appointments/{appt_2_id}/reject",
            headers={"Authorization": f"Bearer {doc_token}"},
            json={"rejection_reason": "Need different slot"},
        )
        assert rej.status_code == 200
        rebook_after_reject = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {pat_a_token}"},
            json={
                "doctor_user_id": doc_id,
                "start_datetime": slot_11_00,
                "appointment_type": "FOLLOW_UP",
                "appointment_reason": "Rebook rejected slot",
            },
        )
        assert rebook_after_reject.status_code == 201
        assert slot_10_30 != slot_11_00
    finally:
        engine.dispose()
        get_settings.cache_clear()
        reset_database_state()


def test_postgresql_gist_exclusion_constraint_overlap(
    monkeypatch,
) -> None:
    """Verify PostgreSQL GiST exclusion constraint blocks overlapping active bookings with different start times."""
    pg_url = os.environ.get("TEST_POSTGRES_URL", "").strip()
    if not pg_url:
        pytest.skip(
            "TEST_POSTGRES_URL not configured; PostgreSQL GiST exclusion constraint verified by DDL inspection only, not live PostgreSQL execution."
        )

    monkeypatch.setenv("DATABASE_URL", pg_url)
    get_settings.cache_clear()
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(pg_url)
    SessionLocal = sessionmaker(bind=engine)
    db1 = SessionLocal()
    db2 = SessionLocal()
    try:
        doc = User(
            email="pg.doc@example.com",
            password_hash=hash_password("StrongPass!2026"),
            full_name="PG Doctor",
            role=UserRole.DOCTOR.value,
            account_status=AccountStatus.ACTIVE.value,
            is_active=True,
        )
        pat = User(
            email="pg.pat@example.com",
            password_hash=hash_password("StrongPass!2026"),
            full_name="PG Patient",
            role=UserRole.PATIENT.value,
            account_status=AccountStatus.ACTIVE.value,
            is_active=True,
        )
        db1.add_all([doc, pat])
        db1.commit()

        s1 = datetime(2027, 1, 10, 4, 30, tzinfo=timezone.utc)
        e1 = datetime(2027, 1, 10, 5, 0, tzinfo=timezone.utc)
        s2 = datetime(2027, 1, 10, 4, 45, tzinfo=timezone.utc)
        e2 = datetime(2027, 1, 10, 5, 15, tzinfo=timezone.utc)

        a1 = Appointment(
            patient_user_id=pat.id,
            doctor_user_id=doc.id,
            appointment_date=s1.date(),
            start_datetime=s1,
            end_datetime=e1,
            appointment_type=AppointmentType.INITIAL_CONSULTATION.value,
            appointment_reason="PG first",
            status=AppointmentStatus.CONFIRMED.value,
        )
        db1.add(a1)
        db1.commit()

        a2 = Appointment(
            patient_user_id=pat.id,
            doctor_user_id=doc.id,
            appointment_date=s2.date(),
            start_datetime=s2,
            end_datetime=e2,
            appointment_type=AppointmentType.INITIAL_CONSULTATION.value,
            appointment_reason="PG overlapping different start",
            status=AppointmentStatus.PENDING.value,
        )
        db2.add(a2)
        with pytest.raises(IntegrityError):
            db2.commit()
        db2.rollback()
    finally:
        db1.close()
        db2.close()
        engine.dispose()
        get_settings.cache_clear()
