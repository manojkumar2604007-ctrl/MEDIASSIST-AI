from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import get_settings


def test_alembic_upgrade_and_downgrade_isolated_db(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_file = tmp_path / "alembic_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "migrations"))

    try:
        # Upgrade all migrations (Phase 2 + Phase 3 + Phase 4 + Phase 5 + Phase 6 + Phase 7 + Phase 8)
        command.upgrade(alembic_cfg, "head")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "users",
            "refresh_sessions",
            "doctor_auth_profiles",
            "patient_profiles",
            "doctor_profiles",
            "doctor_verification_applications",
            "doctor_verification_documents",
            "patient_consents",
            "audit_logs",
            "patient_eye_medical_histories",
            "eye_medical_encounters",
            "eye_examination_records",
            "eye_diagnoses",
            "eye_medical_record_versions",
            "fundus_images",
            "oct_records",
            "vision_tests",
            "medical_documents",
            "document_ocr_jobs",
            "document_extracted_text",
            "document_extracted_fields",
            "patient_ai_consents",
            "medical_document_chunks",
            "rag_indexing_jobs",
            "ai_conversations",
            "ai_messages",
            "ai_message_sources",
            "fundus_ai_analyses",
            "fundus_ai_predictions",
            "fundus_ai_reviews",
            "doctor_availability",
            "doctor_availability_exceptions",
            "appointments",
            "appointment_reschedule_requests",
            "consultations",
            "notifications",
        }.issubset(tables)

        # Verify foreign keys and indexes on Phase 4..10 tables
        doc_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("doctor_verification_documents")}
        assert {"doctor_verification_applications", "users"}.issubset(doc_fks)
        consent_indexes = {idx["name"] for idx in inspector.get_indexes("patient_consents")}
        assert "ix_patient_consents_patient_doctor_status" in consent_indexes

        enc_indexes = {idx["name"] for idx in inspector.get_indexes("eye_medical_encounters")}
        assert {"ix_eye_medical_encounters_patient_visit", "ix_eye_medical_encounters_doctor_patient"}.issubset(enc_indexes)
        version_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("eye_medical_record_versions")}
        assert {"eye_medical_encounters", "eye_medical_record_versions", "users"}.issubset(version_fks)

        fundus_indexes = {idx["name"] for idx in inspector.get_indexes("fundus_images")}
        assert "ix_fundus_images_patient_uploaded" in fundus_indexes
        oct_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("oct_records")}
        assert {"users", "eye_medical_encounters"}.issubset(oct_fks)
        vision_indexes = {idx["name"] for idx in inspector.get_indexes("vision_tests")}
        assert "ix_vision_tests_patient_test_date" in vision_indexes

        med_doc_indexes = {idx["name"] for idx in inspector.get_indexes("medical_documents")}
        assert "ix_medical_documents_patient_status_uploaded" in med_doc_indexes
        ocr_text_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("document_extracted_text")}
        assert {"medical_documents", "document_ocr_jobs"}.issubset(ocr_text_fks)

        chunk_indexes = {idx["name"] for idx in inspector.get_indexes("medical_document_chunks")}
        assert "ix_medical_document_chunks_patient_type_active" in chunk_indexes
        msg_src_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("ai_message_sources")}
        assert {"ai_messages", "medical_document_chunks", "medical_documents"}.issubset(msg_src_fks)

        fundus_ai_indexes = {idx["name"] for idx in inspector.get_indexes("fundus_ai_analyses")}
        assert {"ix_fundus_ai_analyses_image_created", "ix_fundus_ai_analyses_patient_created"}.issubset(fundus_ai_indexes)
        fundus_pred_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("fundus_ai_predictions")}
        assert {"fundus_ai_analyses"}.issubset(fundus_pred_fks)
        fundus_rev_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("fundus_ai_reviews")}
        assert {"fundus_ai_analyses", "users"}.issubset(fundus_rev_fks)

        appt_indexes = {idx["name"] for idx in inspector.get_indexes("appointments")}
        assert {
            "ix_appointments_doctor_start",
            "ix_appointments_patient_start",
            "uq_appointments_doctor_active_slot",
            "ix_appointments_doctor_status_range",
        }.issubset(appt_indexes)
        notif_indexes = {idx["name"] for idx in inspector.get_indexes("notifications")}
        assert "ix_notifications_user_read_created" in notif_indexes
        consult_fks = {fk["referred_table"] for fk in inspector.get_foreign_keys("consultations")}
        assert {"appointments", "users"}.issubset(consult_fks)
        engine.dispose()

        # Downgrade Phase 11 migration -> Phase 10 index removed, Phase 2..10 tables preserved
        command.downgrade(alembic_cfg, "20261212_0009")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        appt_indexes_after_p11 = {
            idx["name"] for idx in inspect(engine).get_indexes("appointments")
        }
        assert "ix_appointments_doctor_status_range" not in appt_indexes_after_p11
        assert "uq_appointments_doctor_active_slot" in appt_indexes_after_p11
        engine.dispose()

        # Downgrade Phase 10 migration only -> Phase 2..9 tables preserved
        command.downgrade(alembic_cfg, "20261212_0008")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p10_downgrade = set(inspect(engine).get_table_names())
        for p10_table in (
            "doctor_availability",
            "doctor_availability_exceptions",
            "appointments",
            "appointment_reschedule_requests",
            "consultations",
            "notifications",
        ):
            assert p10_table not in tables_after_p10_downgrade
        assert {
            "fundus_ai_analyses",
            "fundus_ai_predictions",
            "fundus_ai_reviews",
        }.issubset(tables_after_p10_downgrade)
        engine.dispose()

        # Downgrade Phase 9 migration only -> Phase 2..8 tables preserved
        command.downgrade(alembic_cfg, "20261212_0007")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p9_downgrade = set(inspect(engine).get_table_names())
        for p9_table in (
            "fundus_ai_analyses",
            "fundus_ai_predictions",
            "fundus_ai_reviews",
        ):
            assert p9_table not in tables_after_p9_downgrade
        assert {
            "patient_ai_consents",
            "medical_document_chunks",
            "rag_indexing_jobs",
            "ai_conversations",
            "ai_messages",
            "ai_message_sources",
        }.issubset(tables_after_p9_downgrade)
        engine.dispose()

        # Downgrade Phase 8 migration only -> Phase 2..7 tables preserved
        command.downgrade(alembic_cfg, "20261211_0006")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p8_downgrade = set(inspect(engine).get_table_names())
        for p8_table in (
            "patient_ai_consents",
            "medical_document_chunks",
            "rag_indexing_jobs",
            "ai_conversations",
            "ai_messages",
            "ai_message_sources",
        ):
            assert p8_table not in tables_after_p8_downgrade
        assert {
            "medical_documents",
            "document_ocr_jobs",
            "document_extracted_text",
            "document_extracted_fields",
        }.issubset(tables_after_p8_downgrade)
        engine.dispose()

        # Downgrade Phase 7 migration only -> Phase 2..6 tables preserved
        command.downgrade(alembic_cfg, "20261211_0005")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p7_downgrade = set(inspect(engine).get_table_names())
        for p7_table in (
            "medical_documents",
            "document_ocr_jobs",
            "document_extracted_text",
            "document_extracted_fields",
        ):
            assert p7_table not in tables_after_p7_downgrade
        assert {"fundus_images", "oct_records", "vision_tests"}.issubset(
            tables_after_p7_downgrade
        )
        engine.dispose()

        # Downgrade Phase 6 migration only -> Phase 2..5 tables preserved
        command.downgrade(alembic_cfg, "20261211_0004")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p6_downgrade = set(inspect(engine).get_table_names())
        for p6_table in ("fundus_images", "oct_records", "vision_tests"):
            assert p6_table not in tables_after_p6_downgrade
        assert {
            "users",
            "patient_eye_medical_histories",
            "eye_medical_encounters",
            "eye_examination_records",
            "eye_diagnoses",
            "eye_medical_record_versions",
        }.issubset(tables_after_p6_downgrade)
        engine.dispose()

        # Downgrade Phase 5 migration only -> Phase 2, 3, & 4 tables preserved
        command.downgrade(alembic_cfg, "20261211_0003")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p5_downgrade = set(inspect(engine).get_table_names())
        for p5_table in (
            "patient_eye_medical_histories",
            "eye_medical_encounters",
            "eye_examination_records",
            "eye_diagnoses",
            "eye_medical_record_versions",
        ):
            assert p5_table not in tables_after_p5_downgrade
        assert {
            "users",
            "refresh_sessions",
            "doctor_auth_profiles",
            "patient_profiles",
            "doctor_profiles",
            "doctor_verification_applications",
            "doctor_verification_documents",
            "patient_consents",
            "audit_logs",
        }.issubset(tables_after_p5_downgrade)
        engine.dispose()

        # Downgrade Phase 4 migration only -> Phase 2 & 3 tables preserved
        command.downgrade(alembic_cfg, "20261211_0002")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p4_downgrade = set(inspect(engine).get_table_names())
        for p4_table in (
            "doctor_verification_applications",
            "doctor_verification_documents",
            "patient_consents",
            "audit_logs",
        ):
            assert p4_table not in tables_after_p4_downgrade
        assert {
            "users",
            "refresh_sessions",
            "doctor_auth_profiles",
            "patient_profiles",
            "doctor_profiles",
        }.issubset(tables_after_p4_downgrade)
        engine.dispose()

        # Downgrade Phase 3 migration only -> Phase 2 tables preserved
        command.downgrade(alembic_cfg, "20261211_0001")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_p3_downgrade = set(inspect(engine).get_table_names())
        assert "patient_profiles" not in tables_after_p3_downgrade
        assert "doctor_profiles" not in tables_after_p3_downgrade
        assert {"users", "refresh_sessions", "doctor_auth_profiles"}.issubset(
            tables_after_p3_downgrade
        )
        engine.dispose()

        # Downgrade Phase 2 migration cleanly to base
        command.downgrade(alembic_cfg, "base")
        engine = create_engine(f"sqlite:///{db_file.as_posix()}")
        tables_after_base = set(inspect(engine).get_table_names())
        assert "users" not in tables_after_base
        assert "refresh_sessions" not in tables_after_base
        assert "doctor_auth_profiles" not in tables_after_base
        engine.dispose()
    finally:
        get_settings.cache_clear()
