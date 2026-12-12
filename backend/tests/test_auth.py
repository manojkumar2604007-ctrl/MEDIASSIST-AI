from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Generator
from uuid import uuid4

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.cli.create_admin import create_admin_account
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.rate_limit import login_rate_limiter
from app.core.security import hash_password, verify_password
from app.main import app
from app.models import Base, DoctorAuthProfile, RefreshSession, User, UserRole


@pytest.fixture()
def isolated_env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Settings], None, None]:
    db_file = tmp_path / "test_auth.db"
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JWT_SECRET_KEY="phase2-isolated-test-signing-key-32-bytes-min",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        FRONTEND_URL="http://localhost:3000",
        COOKIE_SECURE=False,
        COOKIE_SAMESITE="lax",
        LOGIN_RATE_LIMIT_ATTEMPTS=5,
        LOGIN_RATE_LIMIT_WINDOW_SECONDS=300,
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
        yield client, TestingSessionLocal, test_settings

    app.dependency_overrides.clear()
    login_rate_limiter.clear()
    engine.dispose()


def _register_patient(
    client: TestClient,
    *,
    full_name: str = "Asha Verma",
    email: str = "asha@example.com",
    password: str = "StrongPass123!",
):
    return client.post(
        "/api/v1/auth/register/patient",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def _register_doctor(
    client: TestClient,
    *,
    full_name: str = "Dr. Rohan Mehta",
    email: str = "mehta@clinic.org",
    password: str = "DoctorPass123!",
):
    return client.post(
        "/api/v1/auth/register/doctor",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def _login(client: TestClient, email: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


def test_password_hashing_and_verification_uses_argon2id() -> None:
    hashed = hash_password("MySecureEyeCarePass1!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("MySecureEyeCarePass1!", hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False
    with pytest.raises(ValueError):
        hash_password("short")


def test_patient_registration_and_role_escalation_rejected(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, _ = isolated_env

    # Attempting to pass role="admin" on public endpoint must be rejected
    escalate = client.post(
        "/api/v1/auth/register/patient",
        json={
            "full_name": "Attacker",
            "email": "attacker@example.com",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
            "role": "admin",
        },
    )
    assert escalate.status_code == 422

    res = _register_patient(client, email="  Asha@Example.COM ")
    assert res.status_code == 201
    body = res.json()
    assert body["success"] is True
    assert body["data"]["user"]["email"] == "asha@example.com"
    assert body["data"]["user"]["role"] == "patient"
    assert "password_hash" not in res.text


def test_doctor_registration_sets_pending_verification(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, SessionLocal, _ = isolated_env
    res = _register_doctor(client)
    assert res.status_code == 201
    body = res.json()
    assert body["data"]["user"]["role"] == "doctor"
    assert body["data"]["verification_status"] == "pending"

    with SessionLocal() as db:
        profile = db.execute(select(DoctorAuthProfile)).scalar_one()
        assert profile.verification_status == "pending"


def test_duplicate_and_invalid_email_rejection(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, _ = isolated_env

    invalid = _register_patient(client, email="not-an-email")
    assert invalid.status_code == 422

    first = _register_patient(client, email="dup@example.com")
    assert first.status_code == 201

    dup = _register_patient(client, email="DUP@example.com")
    assert dup.status_code == 409


def test_login_incorrect_password_and_rate_limiting(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, _ = isolated_env
    assert _register_patient(client, email="user@example.com").status_code == 201

    wrong_pw = _login(client, "user@example.com", "WrongPass999!")
    unknown_email = _login(client, "nobody@example.com", "WrongPass999!")
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json()["error"]["message"] == unknown_email.json()["error"]["message"]

    # Exceed rate limit (5 attempts total for same IP+email)
    for _ in range(4):
        _login(client, "user@example.com", "WrongPass999!")
    rate_limited = _login(client, "user@example.com", "StrongPass123!")
    assert rate_limited.status_code == 429


def test_successful_login_me_and_token_validation(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, test_settings = isolated_env
    assert _register_patient(client).status_code == 201

    login_res = _login(client, "asha@example.com", "StrongPass123!")
    assert login_res.status_code == 200
    data = login_res.json()["data"]
    access_token = data["access_token"]
    assert data["user"]["role"] == "patient"
    assert "mediassist_refresh_token" in login_res.cookies
    assert "password_hash" not in login_res.text

    # Missing auth -> 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # Valid access token -> 200
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["data"]["email"] == "asha@example.com"

    # Refresh token passed as Bearer access token -> 401
    refresh_cookie = login_res.cookies.get("mediassist_refresh_token")
    assert refresh_cookie is not None
    wrong_type = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {refresh_cookie}"},
    )
    assert wrong_type.status_code == 401

    # Tampered access token -> 401
    tampered = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}tamper"},
    )
    assert tampered.status_code == 401

    # Expired access token -> 401
    expired_token = jwt.encode(
        {
            "sub": data["user"]["id"],
            "role": "patient",
            "type": "access",
            "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
            "jti": str(uuid4()),
        },
        test_settings.jwt_signing_key,
        algorithm=test_settings.JWT_ALGORITHM,
    )
    expired_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401
    assert expired_res.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_refresh_token_rotation_and_reuse_detection(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, _ = isolated_env
    assert _register_patient(client).status_code == 201

    login_res = _login(client, "asha@example.com", "StrongPass123!")
    assert login_res.status_code == 200
    csrf_1 = login_res.json()["data"]["csrf_token"]
    old_refresh = login_res.cookies.get("mediassist_refresh_token")
    old_csrf_cookie = login_res.cookies.get("mediassist_csrf_token")
    assert old_refresh is not None
    assert old_csrf_cookie is not None

    # Refresh without CSRF header -> 403
    no_csrf = client.post("/api/v1/auth/refresh")
    assert no_csrf.status_code == 403

    # Valid refresh rotates token
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": csrf_1, "Origin": "http://localhost:3000"},
    )
    assert refresh_res.status_code == 200
    new_csrf = refresh_res.json()["data"]["csrf_token"]
    new_refresh = refresh_res.cookies.get("mediassist_refresh_token")
    assert new_refresh is not None
    assert new_refresh != old_refresh

    # Simulate attacker replaying old rotated refresh token + matching old csrf cookie
    client.cookies.set("mediassist_refresh_token", old_refresh)
    client.cookies.set("mediassist_csrf_token", old_csrf_cookie)
    reuse_res = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": csrf_1, "Origin": "http://localhost:3000"},
    )
    assert reuse_res.status_code == 401
    assert reuse_res.json()["error"]["code"] == "REFRESH_TOKEN_REUSE_DETECTED"

    # Entire token family must now be revoked, so even new_refresh is invalidated
    client.cookies.set("mediassist_refresh_token", new_refresh)
    client.cookies.set("mediassist_csrf_token", new_csrf)
    after_revoke = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": new_csrf, "Origin": "http://localhost:3000"},
    )
    assert after_revoke.status_code == 401


def test_logout_revokes_session_and_blocks_refresh(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, _ = isolated_env
    assert _register_patient(client).status_code == 201
    login_res = _login(client, "asha@example.com", "StrongPass123!")
    csrf = login_res.json()["data"]["csrf_token"]
    saved_refresh = login_res.cookies.get("mediassist_refresh_token")
    saved_csrf = login_res.cookies.get("mediassist_csrf_token")
    assert saved_refresh is not None and saved_csrf is not None

    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
    )
    assert logout_res.status_code == 200

    # Replaying logged-out refresh cookie must fail
    client.cookies.set("mediassist_refresh_token", saved_refresh)
    client.cookies.set("mediassist_csrf_token", saved_csrf)
    refresh_after_logout = client.post(
        "/api/v1/auth/refresh",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
    )
    assert refresh_after_logout.status_code == 401


def test_rbac_patient_doctor_admin_and_no_public_admin_register(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, SessionLocal, _ = isolated_env

    # Public admin registration endpoint must not exist
    assert (
        client.post(
            "/api/v1/auth/register/admin",
            json={
                "full_name": "Fake Admin",
                "email": "fake@admin.org",
                "password": "StrongPass123!",
                "confirm_password": "StrongPass123!",
            },
        ).status_code
        == 404
    )

    assert _register_patient(client).status_code == 201
    assert _register_doctor(client).status_code == 201

    with SessionLocal() as db:
        admin_user = create_admin_account(
            db,
            email="admin@mediassist.org",
            full_name="System Admin",
            password="AdminStrongPass123!",
        )
        assert admin_user.role == UserRole.ADMIN.value
        with pytest.raises(ValueError):
            create_admin_account(
                db,
                email="admin@mediassist.org",
                full_name="Duplicate Admin",
                password="AdminStrongPass123!",
            )

    p_token = _login(client, "asha@example.com", "StrongPass123!").json()["data"]["access_token"]
    d_token = _login(client, "mehta@clinic.org", "DoctorPass123!").json()["data"]["access_token"]
    a_token = _login(client, "admin@mediassist.org", "AdminStrongPass123!").json()["data"]["access_token"]

    # Patient access
    assert client.get("/api/v1/patient/test-access", headers={"Authorization": f"Bearer {p_token}"}).status_code == 200
    assert client.get("/api/v1/doctor/test-access", headers={"Authorization": f"Bearer {p_token}"}).status_code == 403
    assert client.get("/api/v1/admin/test-access", headers={"Authorization": f"Bearer {p_token}"}).status_code == 403

    # Doctor access
    assert client.get("/api/v1/doctor/test-access", headers={"Authorization": f"Bearer {d_token}"}).status_code == 200
    assert client.get("/api/v1/patient/test-access", headers={"Authorization": f"Bearer {d_token}"}).status_code == 403
    assert client.get("/api/v1/admin/test-access", headers={"Authorization": f"Bearer {d_token}"}).status_code == 403

    # Admin access
    assert client.get("/api/v1/admin/test-access", headers={"Authorization": f"Bearer {a_token}"}).status_code == 200
    assert client.get("/api/v1/patient/test-access", headers={"Authorization": f"Bearer {a_token}"}).status_code == 403
    assert client.get("/api/v1/doctor/test-access", headers={"Authorization": f"Bearer {a_token}"}).status_code == 403


def test_suspended_account_rejection(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, SessionLocal, _ = isolated_env
    assert _register_patient(client).status_code == 201
    login_res = _login(client, "asha@example.com", "StrongPass123!")
    token = login_res.json()["data"]["access_token"]
    csrf = login_res.json()["data"]["csrf_token"]

    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == "asha@example.com")).scalar_one()
        user.account_status = "suspended"
        db.commit()

    # Existing access token must be rejected
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 403
    # Refresh must be rejected
    assert (
        client.post(
            "/api/v1/auth/refresh",
            headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        ).status_code
        == 403
    )
    # New login must be rejected
    assert _login(client, "asha@example.com", "StrongPass123!").status_code == 403


def test_change_password_and_session_revocation(
    isolated_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, SessionLocal, _ = isolated_env
    assert _register_patient(client).status_code == 201
    assert _register_patient(client, full_name="Other User", email="other@example.com").status_code == 201

    login_1 = _login(client, "asha@example.com", "StrongPass123!")
    token_1 = login_1.json()["data"]["access_token"]
    login_2 = _login(client, "asha@example.com", "StrongPass123!")
    token_2 = login_2.json()["data"]["access_token"]

    # List sessions returns 2 active sessions
    sessions_res = client.get(
        "/api/v1/auth/sessions",
        headers={"Authorization": f"Bearer {token_2}"},
    )
    assert sessions_res.status_code == 200
    sessions = sessions_res.json()["data"]["sessions"]
    assert len(sessions) == 2

    # Revoke first session
    del_res = client.delete(
        f"/api/v1/auth/sessions/{sessions[1]['id']}",
        headers={"Authorization": f"Bearer {token_2}"},
    )
    assert del_res.status_code == 200

    # Other user cannot revoke our session
    other_token = _login(client, "other@example.com", "StrongPass123!").json()["data"]["access_token"]
    cross_del = client.delete(
        f"/api/v1/auth/sessions/{sessions[0]['id']}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert cross_del.status_code == 404

    # Change password revokes remaining active sessions
    cp_res = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {token_1}"},
        json={
            "current_password": "StrongPass123!",
            "new_password": "NewUltraStrongPass9!",
            "confirm_new_password": "NewUltraStrongPass9!",
        },
    )
    assert cp_res.status_code == 200

    with SessionLocal() as db:
        active_left = db.execute(
            select(RefreshSession).where(RefreshSession.revoked_at.is_(None))
        ).scalars().all()
        # Only other@example.com's session remains active
        assert len(active_left) == 1

    # Old password fails, new password succeeds
    assert _login(client, "asha@example.com", "StrongPass123!").status_code == 401
    assert _login(client, "asha@example.com", "NewUltraStrongPass9!").status_code == 200
