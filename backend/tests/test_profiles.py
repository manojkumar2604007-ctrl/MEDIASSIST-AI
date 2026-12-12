from typing import Generator
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.cli.create_admin import create_admin_account
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.rate_limit import login_rate_limiter
from app.main import app
from app.models import Base, DoctorAuthProfile
from app.services.profile_service import get_storage_service
from app.services.storage_service import (
    MAX_PROFILE_IMAGE_BYTES,
    SupabaseStorageService,
    assert_owned_storage_key,
)


class FakeStorageService(SupabaseStorageService):
    """In-memory storage double for testing private image upload, signing, and deletion."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.deleted_keys: list[str] = []

    @property
    def is_configured(self) -> bool:
        return True

    def upload_profile_image(self, *, object_key: str, content: bytes, mime_type: str) -> str:
        self.objects[object_key] = (content, mime_type)
        return object_key

    def create_signed_url(self, object_key: str) -> tuple[str, int]:
        return f"https://fake-supabase.local/storage/v1/object/sign/profile-images/{object_key}?token=signed", 300

    def delete_object(self, object_key: str) -> None:
        self.deleted_keys.append(object_key)
        self.objects.pop(object_key, None)


@pytest.fixture()
def profile_env(tmp_path) -> Generator[tuple[TestClient, sessionmaker[Session], FakeStorageService], None, None]:
    db_file = tmp_path / "test_profiles.db"
    test_settings = Settings(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        JWT_SECRET_KEY="phase3-isolated-test-signing-key-32-bytes-min",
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
    fake_storage = FakeStorageService(test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_storage_service] = lambda: fake_storage
    login_rate_limiter.clear()

    with TestClient(app) as client:
        yield client, TestingSessionLocal, fake_storage

    app.dependency_overrides.clear()
    login_rate_limiter.clear()
    engine.dispose()


def _create_and_login(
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


def test_patient_profile_crud_duplicate_and_completion(profile_env) -> None:
    client, _, _ = profile_env
    token, user_id = _create_and_login(
        client, role="patient", full_name="Asha Verma", email="asha@eye.org"
    )
    headers = {"Authorization": f"Bearer {token}"}

    # Before creation -> 404 on /me, completion works from user fields (2/10 = 20%)
    assert client.get("/api/v1/patients/me", headers=headers).status_code == 404
    comp_before = client.get("/api/v1/patients/me/completion", headers=headers)
    assert comp_before.status_code == 200
    assert comp_before.json()["data"]["completion_percentage"] == 20

    # Create profile
    create_res = client.post(
        "/api/v1/patients/profile",
        headers=headers,
        json={
            "full_name": "Asha K Verma",
            "date_of_birth": "1992-05-14",
            "gender": "female",
            "phone_number": "+91 9876543210",
            "city": "Bengaluru",
            "state": "Karnataka",
            "country": "India",
            "preferred_language": "English",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()["data"]
    assert created["user_id"] == user_id
    assert created["full_name"] == "Asha K Verma"
    # 8/10 fields completed (missing address, profile_picture) => 80%
    assert created["profile_completion_percentage"] == 80
    assert "address" in created["completion"]["missing_fields"]

    # Duplicate creation rejected (409)
    dup_res = client.post("/api/v1/patients/profile", headers=headers, json={})
    assert dup_res.status_code == 409

    # Retrieve & Update
    assert client.get("/api/v1/patients/me", headers=headers).status_code == 200
    patch_res = client.patch(
        "/api/v1/patients/me",
        headers=headers,
        json={"address_line_1": "12 Residency Road", "emergency_contact_name": "Ravi Verma"},
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()["data"]
    assert updated["address_line_1"] == "12 Residency Road"
    assert updated["profile_completion_percentage"] == 90


def test_doctor_profile_crud_validation_and_verification_protection(profile_env) -> None:
    client, SessionLocal, _ = profile_env
    token, user_id = _create_and_login(
        client, role="doctor", full_name="Dr. Rohan Mehta", email="mehta@clinic.org"
    )
    headers = {"Authorization": f"Bearer {token}"}

    # Reject negative experience, negative fee, invalid specialization, and verification_status tampering
    assert (
        client.post(
            "/api/v1/doctors/profile",
            headers=headers,
            json={"experience_years": -2},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/doctors/profile",
            headers=headers,
            json={"consultation_fee": -100},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/doctors/profile",
            headers=headers,
            json={"specialization": "Cardiology"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/doctors/profile",
            headers=headers,
            json={"verification_status": "verified"},
        ).status_code
        == 422
    )

    # Create valid doctor profile
    create_res = client.post(
        "/api/v1/doctors/profile",
        headers=headers,
        json={
            "professional_title": "Senior Consultant",
            "specialization": "retina specialist",
            "qualification": "MBBS, MS (Ophthalmology)",
            "experience_years": 12,
            "medical_registration_number": "MCI-2014-9981",
            "clinic_name": "Vision Care Eye Institute",
            "phone_number": "+91 9811122233",
            "consultation_fee": 750.0,
            "consultation_mode": "hybrid",
            "languages_spoken": ["English", "Hindi", "english"],
            "professional_bio": "Retina and diabetic retinopathy specialist.",
        },
    )
    assert create_res.status_code == 201
    doc_data = create_res.json()["data"]
    assert doc_data["specialization"] == "Retina Specialist"
    assert doc_data["verification_status"] == "pending"
    assert doc_data["languages_spoken"] == ["English", "Hindi"]
    # 10/11 completed (missing profile_picture) => 91%
    assert doc_data["profile_completion_percentage"] == 91

    # Update cannot override verification_status
    assert (
        client.patch(
            "/api/v1/doctors/me",
            headers=headers,
            json={"verification_status": "verified"},
        ).status_code
        == 422
    )

    with SessionLocal() as db:
        auth_prof = db.execute(
            select(DoctorAuthProfile).where(DoctorAuthProfile.user_id == UUID(user_id))
        ).scalar_one()
        assert auth_prof.verification_status == "pending"


def test_profile_authorization_ownership_and_admin_access(profile_env) -> None:
    client, SessionLocal, _ = profile_env

    # Unauthenticated access rejected
    assert client.get("/api/v1/patients/me").status_code == 401
    assert client.get("/api/v1/doctors/me").status_code == 401
    assert client.get("/api/v1/admin/users").status_code == 401

    p1_tok, p1_id = _create_and_login(
        client, role="patient", full_name="Patient One", email="p1@eye.org"
    )
    p2_tok, p2_id = _create_and_login(
        client, role="patient", full_name="Patient Two", email="p2@eye.org"
    )
    d1_tok, d1_id = _create_and_login(
        client, role="doctor", full_name="Doctor One", email="d1@eye.org"
    )
    d2_tok, _ = _create_and_login(
        client, role="doctor", full_name="Doctor Two", email="d2@eye.org"
    )

    p1_prof = client.post(
        "/api/v1/patients/profile",
        headers={"Authorization": f"Bearer {p1_tok}"},
        json={"city": "Pune"},
    ).json()["data"]
    d1_prof = client.post(
        "/api/v1/doctors/profile",
        headers={"Authorization": f"Bearer {d1_tok}"},
        json={"specialization": "Optometry"},
    ).json()["data"]

    # Cross-role forbidden
    assert client.get("/api/v1/doctors/me", headers={"Authorization": f"Bearer {p1_tok}"}).status_code == 403
    assert client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {d1_tok}"}).status_code == 403

    # Patient accessing another patient -> 403
    assert (
        client.get(
            f"/api/v1/patients/{p1_prof['id']}",
            headers={"Authorization": f"Bearer {p2_tok}"},
        ).status_code
        == 403
    )
    # Doctor accessing patient profile -> 403
    assert (
        client.get(
            f"/api/v1/patients/{p1_prof['id']}",
            headers={"Authorization": f"Bearer {d1_tok}"},
        ).status_code
        == 403
    )
    # Doctor accessing another doctor -> 403
    assert (
        client.get(
            f"/api/v1/doctors/{d1_prof['id']}",
            headers={"Authorization": f"Bearer {d2_tok}"},
        ).status_code
        == 403
    )
    # Patient accessing doctor -> 403
    assert (
        client.get(
            f"/api/v1/doctors/{d1_prof['id']}",
            headers={"Authorization": f"Bearer {p1_tok}"},
        ).status_code
        == 403
    )

    # Admin provisioning & profile oversight
    with SessionLocal() as db:
        create_admin_account(
            db,
            email="admin@eye.org",
            full_name="Platform Admin",
            password="AdminStrongPass123!",
        )
    a_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@eye.org", "password": "AdminStrongPass123!"},
    ).json()["data"]["access_token"]
    a_headers = {"Authorization": f"Bearer {a_tok}"}

    assert client.get(f"/api/v1/patients/{p1_prof['id']}", headers=a_headers).status_code == 200
    assert client.get(f"/api/v1/doctors/{d1_prof['id']}", headers=a_headers).status_code == 200

    search_res = client.get("/api/v1/admin/users?search=p1@eye.org", headers=a_headers)
    assert search_res.status_code == 200
    assert search_res.json()["data"]["total"] == 1
    assert search_res.json()["data"]["users"][0]["id"] == p1_id

    detail_res = client.get(f"/api/v1/admin/users/{d1_id}", headers=a_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["data"]["doctor_profile"]["specialization"] == "Optometry"

    # Invalid patient fields
    assert (
        client.post(
            "/api/v1/patients/profile",
            headers={"Authorization": f"Bearer {p2_tok}"},
            json={"date_of_birth": "2999-01-01"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/patients/profile",
            headers={"Authorization": f"Bearer {p2_tok}"},
            json={"user_id": p1_id},
        ).status_code
        == 422
    )


def test_profile_image_validation_ownership_and_lifecycle(profile_env) -> None:
    client, _, fake_storage = profile_env
    token, user_id = _create_and_login(
        client, role="patient", full_name="Image Patient", email="img@eye.org"
    )
    headers = {"Authorization": f"Bearer {token}"}

    # Reject executable disguised as .jpg
    bad_magic = client.post(
        "/api/v1/profiles/me/image",
        headers=headers,
        files={"file": ("avatar.jpg", b"MZ\x90\x00not-an-image", "image/jpeg")},
    )
    assert bad_magic.status_code == 400

    # Reject disallowed extension (.svg)
    bad_ext = client.post(
        "/api/v1/profiles/me/image",
        headers=headers,
        files={"file": ("avatar.svg", b"<svg></svg>", "image/svg+xml")},
    )
    assert bad_ext.status_code == 400

    # Reject oversized image (> 2 MB)
    oversized = b"\x89PNG\r\n\x1a\n" + (b"0" * (MAX_PROFILE_IMAGE_BYTES + 10))
    too_big = client.post(
        "/api/v1/profiles/me/image",
        headers=headers,
        files={"file": ("big.png", oversized, "image/png")},
    )
    assert too_big.status_code == 413

    # Upload valid PNG
    valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    up1 = client.post(
        "/api/v1/profiles/me/image",
        headers=headers,
        files={"file": ("portrait.png", valid_png, "image/png")},
    )
    assert up1.status_code == 200
    up1_data = up1.json()["data"]
    assert up1_data["has_image"] is True
    assert "signed" in up1_data["signed_url"]
    assert len(fake_storage.objects) == 1
    first_key = next(iter(fake_storage.objects.keys()))
    assert first_key.startswith(f"patient/{user_id}/")

    # Replace with valid JPEG -> deletes old key
    valid_jpg = b"\xff\xd8\xff\xe0\x00\x10JFIF"
    up2 = client.post(
        "/api/v1/profiles/me/image",
        headers=headers,
        files={"file": ("portrait.jpeg", valid_jpg, "image/jpeg")},
    )
    assert up2.status_code == 200
    assert first_key in fake_storage.deleted_keys
    assert len(fake_storage.objects) == 1

    # GET signed URL
    get_img = client.get("/api/v1/profiles/me/image", headers=headers)
    assert get_img.status_code == 200
    assert get_img.json()["data"]["has_image"] is True

    # DELETE image -> removes from storage & updates completion
    del_img = client.delete("/api/v1/profiles/me/image", headers=headers)
    assert del_img.status_code == 200
    assert del_img.json()["data"]["has_image"] is False
    assert len(fake_storage.objects) == 0

    # Ownership / path traversal helper check
    other_uid = uuid4()
    with pytest.raises(AppError):
        assert_owned_storage_key(f"patient/{other_uid}/pic.png", user_id=UUID(user_id), role="patient")
    with pytest.raises(AppError):
        assert_owned_storage_key(f"patient/{user_id}/../secret.png", user_id=UUID(user_id), role="patient")
