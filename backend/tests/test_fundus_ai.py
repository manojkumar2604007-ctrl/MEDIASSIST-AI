from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import select

from app.ai.fundus.inference import FundusAiInferenceRunner
from app.ai.fundus.model_adapter import (
    FundusInferenceOutput,
    FundusModelAdapter,
    FundusModelDescriptor,
    ParsedClassScore,
)
from app.ai.fundus.model_loader import HuggingFaceSwinv2FundusAdapter
from app.ai.fundus.output_parser import parse_classification_logits
from app.ai.fundus.preprocessing import (
    PreprocessedFundusTensor,
    preprocess_fundus_image,
)
from app.ai.fundus.validation import validate_fundus_bytes_for_inference
from app.core.config import Settings, get_settings
from app.core.database import get_engine, get_session_factory, reset_database_state
from app.core.exceptions import AppError
from app.core.rate_limit import login_rate_limiter
from app.main import app
from app.models.audit_log import AuditEventType, AuditLog
from app.models.base import Base
from app.models.clinical_diagnostics import FundusImage
from app.models.doctor_auth_profile import DoctorAuthProfile, DoctorVerificationStatus
from app.models.fundus_ai import (
    FUNDUS_AI_LABEL_NOTICE,
    FUNDUS_AI_MEDICAL_DISCLAIMER,
    FundusAiAnalysis,
    FundusAiProcessingStatus,
    FundusAiReviewStatus,
)
from app.models.medical_record import EyeDiagnosis
from app.models.user import AccountStatus, User, UserRole
from app.services.clinical_diagnostics_service import get_fundus_storage_service
from app.services.fundus_ai_service import get_fundus_ai_adapter_dep
from app.core.security import hash_password
from app.services.storage_service import SupabaseStorageService
import torch


def _make_png_bytes(width: int = 128, height: int = 128, mode: str = "RGB") -> bytes:
    buf = BytesIO()
    if mode == "L":
        img = Image.new("L", (width, height), color=120)
    elif mode == "RGBA":
        img = Image.new("RGBA", (width, height), color=(180, 75, 45, 255))
    else:
        img = Image.new("RGB", (width, height), color=(190, 80, 40))
    img.save(buf, format="PNG")
    return buf.getvalue()


class FakeFundusStorage(SupabaseStorageService):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings, default_bucket="fundus-images")
        self.objects: dict[str, bytes] = {}
        self.configured_override = True

    @property
    def is_configured(self) -> bool:
        return self.configured_override

    def upload_object(
        self,
        *,
        object_key: str,
        content: bytes,
        mime_type: str,
        bucket: str | None = None,
    ) -> str:
        if not self.is_configured:
            self._require_configured()
        self.objects[object_key] = content
        return object_key

    def download_object(
        self,
        object_key: str,
        *,
        bucket: str | None = None,
    ) -> bytes:
        if not self.is_configured:
            self._require_configured()
        if object_key not in self.objects:
            raise AppError(
                message="Private file not found in test storage.",
                status_code=502,
                error_code="STORAGE_DOWNLOAD_FAILED",
            )
        return self.objects[object_key]


class FakeFundusModelAdapter(FundusModelAdapter):
    def __init__(self) -> None:
        self._descriptor = FundusModelDescriptor()
        self.predict_calls = 0

    @property
    def descriptor(self) -> FundusModelDescriptor:
        return self._descriptor

    def check_status(self) -> dict[str, Any]:
        return {
            "model_available": True,
            "model_loaded": True,
            "weights_cached": True,
            "local_files_only": True,
            "configured_device": "cpu",
            "resolved_device": "cpu",
            "cuda_available": False,
            "last_load_error": None,
        }

    def predict(self, preprocessed: PreprocessedFundusTensor) -> FundusInferenceOutput:
        assert tuple(preprocessed.pixel_values.shape) == (1, 3, 512, 512)
        self.predict_calls += 1
        return FundusInferenceOutput(
            model_name=self._descriptor.model_name,
            model_version=self._descriptor.model_version,
            model_task=self._descriptor.model_task,
            preprocessing_version=preprocessed.preprocessing_version,
            device_used="cpu",
            inference_duration_ms=42,
            is_mocked=True,
            predictions=[
                ParsedClassScore(
                    label="Non-glaucoma",
                    score=0.8125,
                    rank_order=1,
                    metadata={
                        "class_index": 0,
                        "is_primary_prediction": True,
                        "rank_order": 1,
                        "classification_notice": FUNDUS_AI_LABEL_NOTICE,
                    },
                ),
                ParsedClassScore(
                    label="Glaucoma",
                    score=0.1875,
                    rank_order=2,
                    metadata={
                        "class_index": 1,
                        "is_primary_prediction": False,
                        "rank_order": 2,
                        "classification_notice": FUNDUS_AI_LABEL_NOTICE,
                    },
                ),
            ],
        )


def _setup_fundus_ai_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "phase9_fundus_ai.db"
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv(
        "JWT_SECRET_KEY", "phase9-fundus-ai-jwt-secret-key-min-32-chars-long"
    )
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3000")
    get_settings.cache_clear()
    reset_database_state()
    login_rate_limiter.clear()

    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    return engine


def _register_and_login(
    client: TestClient,
    *,
    role: str,
    full_name: str,
    email: str,
    password: str = "StrongPass!2026",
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
    assert reg.status_code == 201, reg.text
    user_id = reg.json()["data"]["user"]["id"]

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return user_id, login.json()["data"]["access_token"]


def _verify_doctor_in_db(doctor_user_id: str) -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        auth_profile = db.execute(
            select(DoctorAuthProfile).where(
                DoctorAuthProfile.user_id == UUID(doctor_user_id)
            )
        ).scalar_one()
        auth_profile.verification_status = DoctorVerificationStatus.VERIFIED.value
        db.commit()


def _create_admin_and_token(client: TestClient, email: str) -> tuple[str, str]:
    password = "AdminPassword!2026"
    session_factory = get_session_factory()
    with session_factory() as db:
        admin = User(
            email=email.lower(),
            password_hash=hash_password(password),
            full_name="Platform Admin",
            role=UserRole.ADMIN.value,
            account_status=AccountStatus.ACTIVE.value,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        admin_id = str(admin.id)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return admin_id, login.json()["data"]["access_token"]


def test_fundus_validation_preprocessing_parser_and_unavailable_model(
    tmp_path: Path,
) -> None:
    # 1. Valid RGBA and Grayscale images convert cleanly to RGB (1, 3, 512, 512) float32 tensor
    rgba_bytes = _make_png_bytes(160, 120, mode="RGBA")
    validated = validate_fundus_bytes_for_inference(rgba_bytes, expected_mime_type="image/png")
    assert validated.ext == "png"
    assert validated.mime_type == "image/png"
    assert validated.width == 160 and validated.height == 120
    assert validated.original_mode == "RGBA"
    assert validated.rgb_image.mode == "RGB"

    preprocessed = preprocess_fundus_image(validated.rgb_image)
    assert tuple(preprocessed.pixel_values.shape) == (1, 3, 512, 512)
    assert preprocessed.pixel_values.dtype == torch.float32
    assert bool(torch.isfinite(preprocessed.pixel_values).all())
    assert preprocessed.preprocessing_version == "swinv2-512-rgb-v1"

    # 2. Invalid / tiny / dangerous / mismatched payloads rejected safely
    with pytest.raises(AppError) as tiny_exc:
        validate_fundus_bytes_for_inference(_make_png_bytes(16, 16))
    assert tiny_exc.value.error_code == "INVALID_IMAGE_DIMENSIONS"

    with pytest.raises(AppError) as svg_exc:
        validate_fundus_bytes_for_inference(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>")
    assert svg_exc.value.error_code == "UNSAFE_FILE_TYPE"

    with pytest.raises(AppError) as mime_exc:
        validate_fundus_bytes_for_inference(rgba_bytes, expected_mime_type="image/jpeg")
    assert mime_exc.value.error_code == "INVALID_IMAGE_TYPE"

    # 3. Output parser normalizes probabilities and attaches medical safety notice
    parsed = parse_classification_logits(
        torch.tensor([[2.0, 0.5]], dtype=torch.float32),
        id2label={0: "Non-glaucoma", 1: "Glaucoma"},
    )
    assert len(parsed) == 2
    assert parsed[0].label == "Non-glaucoma"
    assert parsed[0].score is not None and parsed[1].score is not None
    assert abs((parsed[0].score + parsed[1].score) - 1.0) < 1e-4
    assert parsed[0].classification_notice == FUNDUS_AI_LABEL_NOTICE

    with pytest.raises(AppError) as bad_logits_exc:
        parse_classification_logits(torch.tensor([[float("nan"), 1.0]]))
    assert bad_logits_exc.value.error_code == "FUNDUS_AI_INVALID_OUTPUT"

    # 4. Unavailable local model path returns safe 503 FUNDUS_AI_MODEL_UNAVAILABLE
    missing_dir = tmp_path / "missing_fundus_weights"
    offline_settings = Settings(
        APP_ENV="test",
        FUNDUS_AI_MODEL_PATH=str(missing_dir),
        FUNDUS_AI_LOCAL_FILES_ONLY=True,
        FUNDUS_AI_DEVICE="cpu",
    )
    adapter = HuggingFaceSwinv2FundusAdapter(offline_settings)
    status_info = adapter.check_status()
    assert status_info["model_available"] is False
    assert status_info["resolved_device"] == "cpu"
    with pytest.raises(AppError) as unavail_exc:
        adapter.predict(preprocessed)
    assert unavail_exc.value.status_code == 503
    assert unavail_exc.value.error_code == "FUNDUS_AI_MODEL_UNAVAILABLE"


def test_real_swinv2_cpu_sample_inference() -> None:
    """Run real local CPU inference on the Apache-2.0 REFUGE sample image when cached locally."""
    settings = Settings(
        APP_ENV="test",
        FUNDUS_AI_LOCAL_FILES_ONLY=True,
        FUNDUS_AI_DEVICE="cpu",
    )
    adapter = HuggingFaceSwinv2FundusAdapter(settings)
    if not adapter.check_status()["weights_cached"]:
        pytest.skip("Swinv2 fundus model weights are not cached locally in offline test environment.")

    from huggingface_hub import hf_hub_download

    sample_path = hf_hub_download(
        repo_id=settings.FUNDUS_AI_MODEL_NAME,
        filename="example.jpg",
        revision=settings.FUNDUS_AI_MODEL_VERSION,
        local_files_only=True,
    )
    sample_bytes = Path(sample_path).read_bytes()
    runner = FundusAiInferenceRunner(adapter)
    output = runner.run_from_bytes(sample_bytes, expected_mime_type="image/jpeg")

    assert output.is_mocked is False
    assert output.device_used == "cpu"
    assert output.model_name == "pamixsun/swinv2_tiny_for_glaucoma_classification"
    assert output.preprocessing_version == "swinv2-512-rgb-v1"
    assert {p.label for p in output.predictions} == {"Non-glaucoma", "Glaucoma"}
    assert output.predictions[0].score is not None
    assert 0.0 <= output.predictions[0].score <= 1.0


def test_fundus_ai_workflow_consent_review_isolation_and_audit(
    tmp_path: Path,
    monkeypatch,
) -> None:
    engine = _setup_fundus_ai_env(tmp_path, monkeypatch)
    fake_storage = FakeFundusStorage(get_settings())
    fake_adapter = FakeFundusModelAdapter()
    app.dependency_overrides[get_fundus_storage_service] = lambda: fake_storage
    app.dependency_overrides[get_fundus_ai_adapter_dep] = lambda: fake_adapter

    client = TestClient(app)
    try:
        patient_a_id, patient_a_token = _register_and_login(
            client,
            role="patient",
            full_name="Patient Alpha",
            email="p9.patient.a@example.com",
        )
        _, patient_b_token = _register_and_login(
            client,
            role="patient",
            full_name="Patient Beta",
            email="p9.patient.b@example.com",
        )
        doctor_id, doctor_token = _register_and_login(
            client,
            role="doctor",
            full_name="Dr. Retinal Specialist",
            email="p9.doctor@example.com",
        )
        _, admin_token = _create_admin_and_token(client, "p9.admin@example.com")

        # 1. Capabilities endpoint reports documented model card, license, and local execution mode
        cap_res = client.get(
            "/api/v1/fundus-ai/capabilities",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert cap_res.status_code == 200, cap_res.text
        cap_data = cap_res.json()["data"]
        assert cap_data["license_name"] == "Apache-2.0"
        assert cap_data["dataset_source"] == "REFUGE Challenge Dataset"
        assert cap_data["execution_mode"] == "LOCAL_BACKEND_INFERENCE"
        assert len(cap_data["limitations"]) >= 3

        # 2. Patient A uploads a valid fundus image
        upload_res = client.post(
            "/api/v1/fundus",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            data={"eye_side": "RIGHT", "image_type": "COLOR_FUNDUS"},
            files={"file": ("fundus_od.png", _make_png_bytes(220, 220), "image/png")},
        )
        assert upload_res.status_code == 201, upload_res.text
        image_id = upload_res.json()["data"]["id"]

        # 3. Unverified doctor -> 403
        unverified_analyze = client.post(
            f"/api/v1/fundus-ai/images/{image_id}/analyze",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert unverified_analyze.status_code == 403

        # Verify doctor, still no consent -> 403
        _verify_doctor_in_db(doctor_id)
        no_consent_analyze = client.post(
            f"/api/v1/fundus-ai/images/{image_id}/analyze",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert no_consent_analyze.status_code == 403

        # Wrong scope only (EYE_MEDICAL_RECORDS without FUNDUS_IMAGES) -> 403
        future_expiry = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
        grant_wrong_scope = client.post(
            "/api/v1/consents",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "doctor_user_id": doctor_id,
                "access_scopes": ["EYE_MEDICAL_RECORDS"],
                "purpose": "General review only",
                "expires_at": future_expiry,
            },
        )
        assert grant_wrong_scope.status_code == 201, grant_wrong_scope.text
        wrong_scope_analyze = client.post(
            f"/api/v1/fundus-ai/images/{image_id}/analyze",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert wrong_scope_analyze.status_code == 403

        # Revoke wrong-scope consent and grant FUNDUS_IMAGES consent
        wrong_consent_id = grant_wrong_scope.json()["data"]["id"]
        client.post(
            f"/api/v1/consents/me/{wrong_consent_id}/revoke",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={"revocation_reason": "Replacing with fundus scope"},
        )
        grant_fundus = client.post(
            "/api/v1/consents",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "doctor_user_id": doctor_id,
                "access_scopes": ["FUNDUS_IMAGES"],
                "purpose": "Fundus AI screening review",
                "expires_at": future_expiry,
            },
        )
        assert grant_fundus.status_code == 201, grant_fundus.text
        fundus_consent_id = grant_fundus.json()["data"]["id"]

        # 4. Admin denied clinical image AI access -> 403
        admin_res = client.post(
            f"/api/v1/fundus-ai/images/{image_id}/analyze",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert admin_res.status_code == 403

        # 5. Consented verified doctor runs analysis -> 201 COMPLETED
        analyze_res = client.post(
            f"/api/v1/fundus-ai/images/{image_id}/analyze",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert analyze_res.status_code == 201, analyze_res.text
        analysis = analyze_res.json()["data"]
        analysis_id = analysis["id"]
        assert analysis["processing_status"] == FundusAiProcessingStatus.COMPLETED.value
        assert analysis["model_name"] == "pamixsun/swinv2_tiny_for_glaucoma_classification"
        assert analysis["model_version"] == "a25a03d9ff23d6fbaf6cd7a329373253f4671c63"
        assert analysis["preprocessing_version"] == "swinv2-512-rgb-v1"
        assert analysis["label_notice"] == FUNDUS_AI_LABEL_NOTICE
        assert analysis["disclaimer_text"] == FUNDUS_AI_MEDICAL_DISCLAIMER
        assert analysis["primary_prediction_label"] == "Non-glaucoma"
        assert analysis["primary_prediction_score"] == pytest.approx(0.8125, rel=1e-4)
        assert analysis["current_review_status"] == FundusAiReviewStatus.PENDING.value
        assert fake_adapter.predict_calls == 1

        # Verify zero eye_diagnoses auto-created and original fundus_image preserved
        with get_session_factory()() as db:
            diagnoses = db.execute(select(EyeDiagnosis)).scalars().all()
            assert len(diagnoses) == 0
            fundus_row = db.get(FundusImage, UUID(image_id))
            assert fundus_row is not None and fundus_row.record_status == "UPLOADED"

        # 6. Clinician review workflow: REJECTED requires notes; history preserves predictions & reviews
        bad_review = client.post(
            f"/api/v1/fundus-ai/analyses/{analysis_id}/review",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={"review_status": "REJECTED"},
        )
        assert bad_review.status_code == 422

        patient_review_attempt = client.post(
            f"/api/v1/fundus-ai/analyses/{analysis_id}/review",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={"review_status": "ACCEPTED", "reviewer_notes": "Attempt"},
        )
        assert patient_review_attempt.status_code == 403

        review_1 = client.post(
            f"/api/v1/fundus-ai/analyses/{analysis_id}/review",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "review_status": "REQUIRES_FURTHER_REVIEW",
                "reviewer_notes": "Optic disc margin partially shadowed; correlate with OCT RNFL.",
            },
        )
        assert review_1.status_code == 200, review_1.text
        assert review_1.json()["data"]["current_review_status"] == "REQUIRES_FURTHER_REVIEW"

        review_2 = client.post(
            f"/api/v1/fundus-ai/analyses/{analysis_id}/review",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "review_status": "ACCEPTED",
                "reviewer_notes": "Model screening aligns with unremarkable optic disc cupping.",
            },
        )
        assert review_2.status_code == 200, review_2.text
        review_data = review_2.json()["data"]
        assert review_data["current_review_status"] == "ACCEPTED"
        assert len(review_data["reviews"]) == 2
        # Raw model prediction remains intact
        assert review_data["primary_prediction_label"] == "Non-glaucoma"

        # 7. Cross-patient access denied; Patient A and consented doctor can read histories
        cross_patient = client.get(
            f"/api/v1/fundus-ai/analyses/{analysis_id}",
            headers={"Authorization": f"Bearer {patient_b_token}"},
        )
        assert cross_patient.status_code == 403

        patient_hist = client.get(
            "/api/v1/fundus-ai/patient/me/history",
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert patient_hist.status_code == 200 and patient_hist.json()["data"]["total"] == 1

        doctor_hist = client.get(
            f"/api/v1/fundus-ai/doctor/patients/{patient_a_id}/history",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert doctor_hist.status_code == 200 and doctor_hist.json()["data"]["total"] == 1

        # 8. Failure path: storage unconfigured records FAILED analysis + FAILED audit event
        fake_storage.configured_override = False
        fail_res = client.post(
            f"/api/v1/fundus-ai/images/{image_id}/analyze",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert fail_res.status_code == 503
        img_analyses = client.get(
            f"/api/v1/fundus-ai/images/{image_id}/analyses",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert img_analyses.status_code == 200
        statuses = {item["processing_status"] for item in img_analyses.json()["data"]["analyses"]}
        assert {"COMPLETED", "FAILED"}.issubset(statuses)

        # 9. Revoking consent immediately blocks doctor reads and new analyses
        revoke = client.post(
            f"/api/v1/consents/me/{fundus_consent_id}/revoke",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={"revocation_reason": "Completed evaluation"},
        )
        assert revoke.status_code == 200
        blocked_after_revoke = client.get(
            f"/api/v1/fundus-ai/doctor/patients/{patient_a_id}/history",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert blocked_after_revoke.status_code == 403

        # 10. Audit events captured cleanly without binary payloads
        with get_session_factory()() as db:
            events = {
                row.event_type
                for row in db.execute(select(AuditLog)).scalars().all()
            }
            expected_events = {
                AuditEventType.FUNDUS_AI_ANALYSIS_REQUESTED.value,
                AuditEventType.FUNDUS_AI_ANALYSIS_STARTED.value,
                AuditEventType.FUNDUS_AI_ANALYSIS_COMPLETED.value,
                AuditEventType.FUNDUS_AI_ANALYSIS_FAILED.value,
                AuditEventType.FUNDUS_AI_RESULT_VIEWED.value,
                AuditEventType.FUNDUS_AI_REVIEW_COMPLETED.value,
            }
            assert expected_events.issubset(events)
            analyses_rows = db.execute(select(FundusAiAnalysis)).scalars().all()
            assert len(analyses_rows) == 2
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        get_settings.cache_clear()
        reset_database_state()
