from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory, reset_database_state
from app.core.rate_limit import login_rate_limiter
from app.core.security import hash_password
from app.main import app
from app.models import (
    AuditEventType,
    AuditLog,
    Base,
    DoctorAuthProfile,
    DoctorVerificationStatus,
    EyeDiagnosis,
    NotificationType,
    User,
    UserRole,
)
from app.models.user import AccountStatus
from app.services.appointment_service import appointment_booking_rate_limiter


def _setup_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "phase10_appointments.db"
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv(
        "JWT_SECRET_KEY", "phase10-appointments-jwt-secret-min-32-chars-long"
    )
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:3000")
    monkeypatch.setenv("APP_TIMEZONE", "Asia/Kolkata")
    get_settings.cache_clear()
    reset_database_state()
    login_rate_limiter.clear()
    appointment_booking_rate_limiter.clear()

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


def _verify_doctor(doctor_user_id: str) -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        auth_profile = db.execute(
            select(DoctorAuthProfile).where(
                DoctorAuthProfile.user_id == UUID(doctor_user_id)
            )
        ).scalar_one()
        auth_profile.verification_status = DoctorVerificationStatus.VERIFIED.value
        db.commit()


def _create_admin(client: TestClient, email: str) -> str:
    password = "AdminPassword!2026"
    with get_session_factory()() as db:
        admin = User(
            email=email.lower(),
            password_hash=hash_password(password),
            full_name="Ops Admin",
            role=UserRole.ADMIN.value,
            account_status=AccountStatus.ACTIVE.value,
            is_active=True,
        )
        db.add(admin)
        db.commit()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return login.json()["data"]["access_token"]


def test_doctor_availability_slots_booking_and_reschedule_workflow(
    tmp_path: Path,
    monkeypatch,
) -> None:
    engine = _setup_env(tmp_path, monkeypatch)
    client = TestClient(app)
    try:
        patient_a_id, patient_a_token = _register_and_login(
            client,
            role="patient",
            full_name="Patient Asha",
            email="p10.patient.a@example.com",
        )
        _, patient_b_token = _register_and_login(
            client,
            role="patient",
            full_name="Patient Vikram",
            email="p10.patient.b@example.com",
        )
        doctor_id, doctor_token = _register_and_login(
            client,
            role="doctor",
            full_name="Dr. Priya Nair",
            email="p10.doctor@example.com",
        )
        doctor_2_id, doctor_2_token = _register_and_login(
            client,
            role="doctor",
            full_name="Dr. Unrelated",
            email="p10.doctor2@example.com",
        )
        admin_token = _create_admin(client, "p10.admin@example.com")

        # 1. Unverified doctor cannot configure availability; patient cannot view unverified doctor slots
        target_date = (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=3))
        weekday = target_date.weekday()

        unverified_avail = client.post(
            "/api/v1/appointments/availability",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "weekday": weekday,
                "start_time": "09:00:00",
                "end_time": "12:00:00",
                "slot_duration_minutes": 30,
            },
        )
        assert unverified_avail.status_code == 403

        unverified_slots = client.get(
            f"/api/v1/appointments/doctors/{doctor_id}/slots",
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert unverified_slots.status_code == 403

        # Verify doctors
        _verify_doctor(doctor_id)
        _verify_doctor(doctor_2_id)

        # 2. Invalid schedule ranges & overlapping schedules rejected
        bad_range = client.post(
            "/api/v1/appointments/availability",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "weekday": weekday,
                "start_time": "14:00:00",
                "end_time": "13:00:00",
                "slot_duration_minutes": 30,
            },
        )
        assert bad_range.status_code == 422

        win1 = client.post(
            "/api/v1/appointments/availability",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "weekday": weekday,
                "start_time": "09:00:00",
                "end_time": "13:00:00",
                "slot_duration_minutes": 30,
            },
        )
        assert win1.status_code == 201, win1.text
        win1_id = win1.json()["data"]["id"]

        # Overlapping active schedule rejected (409)
        overlap_win = client.post(
            "/api/v1/appointments/availability",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "weekday": weekday,
                "start_time": "12:30:00",
                "end_time": "15:00:00",
                "slot_duration_minutes": 30,
            },
        )
        assert overlap_win.status_code == 409

        # Afternoon schedule after 13:00-14:00 break succeeds; update & exception supported
        win2 = client.post(
            "/api/v1/appointments/availability",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "weekday": weekday,
                "start_time": "14:00:00",
                "end_time": "16:00:00",
                "slot_duration_minutes": 30,
            },
        )
        assert win2.status_code == 201

        patch_win = client.patch(
            f"/api/v1/appointments/availability/{win1_id}",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={"end_time": "12:00:00"},
        )
        assert patch_win.status_code == 200

        # Add break/block exception from 10:00 to 11:00 on target_date
        break_ex = client.post(
            "/api/v1/appointments/availability/exceptions",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "exception_date": target_date.isoformat(),
                "exception_type": "UNAVAILABLE_PERIOD",
                "start_time": "10:00:00",
                "end_time": "11:00:00",
                "reason": "Surgical round",
            },
        )
        assert break_ex.status_code == 201

        # Add unavailable all-day exception on next day
        holiday_date = target_date + timedelta(days=7)
        holiday_ex = client.post(
            "/api/v1/appointments/availability/exceptions",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "exception_date": holiday_date.isoformat(),
                "exception_type": "UNAVAILABLE_ALL_DAY",
                "reason": "Conference leave",
            },
        )
        assert holiday_ex.status_code == 201

        # 3. Slot generation respects breaks, Asia/Kolkata, and holidays
        slots_res = client.get(
            f"/api/v1/appointments/doctors/{doctor_id}/slots",
            params={
                "start_date": target_date.isoformat(),
                "end_date": holiday_date.isoformat(),
            },
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert slots_res.status_code == 200, slots_res.text
        slot_data = slots_res.json()["data"]
        assert slot_data["app_timezone"] == "Asia/Kolkata"
        target_slots = [s for s in slot_data["slots"] if s["local_date"] == target_date.isoformat()]
        local_starts = [s["local_start_time"] for s in target_slots]
        assert "09:00" in local_starts
        assert "10:00" not in local_starts
        assert "10:30" not in local_starts
        assert "12:00" not in local_starts
        assert "14:00" in local_starts
        assert all(s["local_date"] != holiday_date.isoformat() for s in slot_data["slots"])

        slot_1 = target_slots[0]  # 09:00
        slot_2 = target_slots[1]  # 09:30
        slot_3 = target_slots[2]  # 11:00

        # 4. Booking validation: past slot, break slot, doctor role booking rejected
        past_dt = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
        past_book = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": past_dt,
                "appointment_type": "INITIAL_CONSULTATION",
                "appointment_reason": "Routine eye checkup",
            },
        )
        assert past_book.status_code == 400

        doc_as_patient = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": slot_1["start_datetime"],
                "appointment_type": "INITIAL_CONSULTATION",
                "appointment_reason": "Test",
            },
        )
        assert doc_as_patient.status_code == 403

        break_dt = datetime.combine(
            target_date, datetime.strptime("10:00", "%H:%M").time(), tzinfo=ZoneInfo("Asia/Kolkata")
        ).astimezone(timezone.utc).isoformat()
        break_book = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": break_dt,
                "appointment_type": "INITIAL_CONSULTATION",
                "appointment_reason": "Blocked break period",
            },
        )
        assert break_book.status_code == 409

        # 5. Valid booking by Patient A succeeds; double booking by Patient B on same slot rejected
        book_a = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": slot_1["start_datetime"],
                "appointment_type": "EYE_EXAMINATION",
                "appointment_reason": "Blurry distance vision",
                "patient_notes": "Started 2 weeks ago",
            },
        )
        assert book_a.status_code == 201, book_a.text
        appt_id = book_a.json()["data"]["id"]
        assert book_a.json()["data"]["status"] == "PENDING"

        dup_book_b = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {patient_b_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": slot_1["start_datetime"],
                "appointment_type": "INITIAL_CONSULTATION",
                "appointment_reason": "Competing booking attempt",
            },
        )
        assert dup_book_b.status_code == 409

        # Cross-patient access denied; patient cannot self-confirm; unauthorized doctor denied
        assert (
            client.get(
                f"/api/v1/appointments/{appt_id}",
                headers={"Authorization": f"Bearer {patient_b_token}"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/appointments/{appt_id}/confirm",
                headers={"Authorization": f"Bearer {patient_a_token}"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/appointments/{appt_id}/confirm",
                headers={"Authorization": f"Bearer {doctor_2_token}"},
            ).status_code
            == 403
        )

        # Doctor confirms Patient A's appointment + sends reminder
        confirm_res = client.post(
            f"/api/v1/appointments/{appt_id}/confirm",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert confirm_res.status_code == 200, confirm_res.text
        assert confirm_res.json()["data"]["status"] == "CONFIRMED"

        remind_res = client.post(
            f"/api/v1/appointments/{appt_id}/remind",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert remind_res.status_code == 200

        # 6. Rejection requires reason and releases slot cleanly
        book_b = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {patient_b_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": slot_2["start_datetime"],
                "appointment_type": "FOLLOW_UP",
                "appointment_reason": "Annual IOP check",
            },
        )
        assert book_b.status_code == 201
        appt_b_id = book_b.json()["data"]["id"]

        bad_reject = client.post(
            f"/api/v1/appointments/{appt_b_id}/reject",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={"rejection_reason": " "},
        )
        assert bad_reject.status_code == 422

        reject_res = client.post(
            f"/api/v1/appointments/{appt_b_id}/reject",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={"rejection_reason": "Emergency surgery overlap"},
        )
        assert reject_res.status_code == 200
        assert reject_res.json()["data"]["status"] == "REJECTED"

        # 7. Rescheduling workflow: request -> decline preserves original -> request -> approve updates & frees old slot
        resched_1 = client.post(
            f"/api/v1/appointments/{appt_id}/reschedule",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "proposed_start_datetime": slot_3["start_datetime"],
                "reason": "Morning commute delay",
            },
        )
        assert resched_1.status_code == 200, resched_1.text
        assert resched_1.json()["data"]["status"] == "RESCHEDULE_REQUESTED"
        req1_id = resched_1.json()["data"]["reschedule_requests"][0]["id"]

        # Patient cannot self-approve; second concurrent reschedule rejected
        assert (
            client.post(
                f"/api/v1/appointments/reschedule-requests/{req1_id}/approve",
                headers={"Authorization": f"Bearer {patient_a_token}"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/appointments/{appt_id}/reschedule",
                headers={"Authorization": f"Bearer {doctor_token}"},
                json={
                    "proposed_start_datetime": slot_2["start_datetime"],
                    "reason": "Duplicate pending request",
                },
            ).status_code
            == 409
        )

        # Doctor declines reschedule -> original slot_1 preserved
        decline_res = client.post(
            f"/api/v1/appointments/reschedule-requests/{req1_id}/reject",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert decline_res.status_code == 200
        assert decline_res.json()["data"]["status"] == "CONFIRMED"
        assert decline_res.json()["data"]["local_start_time"] == slot_1["local_start_time"]

        # New reschedule request approved by doctor -> moves to slot_3 & frees slot_1
        resched_2 = client.post(
            f"/api/v1/appointments/{appt_id}/reschedule",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={
                "proposed_start_datetime": slot_3["start_datetime"],
                "reason": "Confirmed morning availability",
            },
        )
        assert resched_2.status_code == 200
        pending_reqs = [
            r
            for r in resched_2.json()["data"]["reschedule_requests"]
            if r["request_status"] == "PENDING"
        ]
        assert len(pending_reqs) == 1
        req2_id = pending_reqs[0]["id"]
        approve_res = client.post(
            f"/api/v1/appointments/reschedule-requests/{req2_id}/approve",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["data"]["status"] == "CONFIRMED"
        assert approve_res.json()["data"]["local_start_time"] == slot_3["local_start_time"]

        # Verify old slot_1 is now free for another booking + cancellation workflow
        book_freed = client.post(
            "/api/v1/appointments",
            headers={"Authorization": f"Bearer {patient_b_token}"},
            json={
                "doctor_user_id": doctor_id,
                "start_datetime": slot_1["start_datetime"],
                "appointment_type": "REPORT_REVIEW",
                "appointment_reason": "Review OCT printout",
            },
        )
        assert book_freed.status_code == 201
        freed_id = book_freed.json()["data"]["id"]

        bad_cancel = client.post(
            f"/api/v1/appointments/{freed_id}/cancel",
            headers={"Authorization": f"Bearer {patient_b_token}"},
            json={"cancellation_reason": " "},
        )
        assert bad_cancel.status_code == 422

        cancel_ok = client.post(
            f"/api/v1/appointments/{freed_id}/cancel",
            headers={"Authorization": f"Bearer {patient_b_token}"},
            json={"cancellation_reason": "Schedule conflict resolved"},
        )
        assert cancel_ok.status_code == 200
        assert cancel_ok.json()["data"]["status"] == "CANCELLED"

        # 8. Consultation workflow & privacy boundaries
        assert (
            client.post(
                f"/api/v1/appointments/{appt_id}/consultation/start",
                headers={"Authorization": f"Bearer {doctor_2_token}"},
            ).status_code
            == 403
        )
        start_c = client.post(
            f"/api/v1/appointments/{appt_id}/consultation/start",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert start_c.status_code == 200
        assert start_c.json()["data"]["consultation_status"] == "IN_PROGRESS"

        upd_c = client.patch(
            f"/api/v1/appointments/{appt_id}/consultation",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "consultation_notes": "Private clinician note: refractive check advised.",
                "consultation_summary": "Visual acuity evaluation conducted.",
                "patient_instructions": "Use lubricating eye drops twice daily.",
                "follow_up_recommended": True,
            },
        )
        assert upd_c.status_code == 200

        # Patient views shared summary/instructions WITHOUT private clinician working notes; Admin denied
        patient_c = client.get(
            f"/api/v1/appointments/{appt_id}/consultation",
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert patient_c.status_code == 200
        assert patient_c.json()["data"]["consultation_summary"] == "Visual acuity evaluation conducted."
        assert patient_c.json()["data"]["consultation_notes"] is None

        assert (
            client.get(
                f"/api/v1/appointments/{appt_id}/consultation",
                headers={"Authorization": f"Bearer {admin_token}"},
            ).status_code
            == 403
        )

        # Complete consultation -> completes appointment and prevents subsequent cancellation
        comp_c = client.post(
            f"/api/v1/appointments/{appt_id}/consultation/complete",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={
                "consultation_summary": "Initial eye evaluation complete; glasses check scheduled.",
                "patient_instructions": "Avoid eye strain; return in 3 months.",
                "follow_up_recommended": True,
            },
        )
        assert comp_c.status_code == 200
        assert comp_c.json()["data"]["consultation_status"] == "COMPLETED"

        cancel_completed = client.post(
            f"/api/v1/appointments/{appt_id}/cancel",
            headers={"Authorization": f"Bearer {patient_a_token}"},
            json={"cancellation_reason": "Already finished"},
        )
        assert cancel_completed.status_code == 409

        # Booking does NOT grant EYE_MEDICAL_RECORDS consent or auto-create EyeDiagnosis
        assert (
            client.get(
                f"/api/v1/medical-records/doctor/patients/{patient_a_id}",
                headers={"Authorization": f"Bearer {doctor_token}"},
            ).status_code
            == 403
        )
        with get_session_factory()() as db:
            assert len(db.execute(select(EyeDiagnosis)).scalars().all()) == 0

        # 9. Admin operational overview (aggregated counts only)
        admin_ov = client.get(
            "/api/v1/appointments/admin/overview",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert admin_ov.status_code == 200
        ov = admin_ov.json()["data"]
        assert ov["total_appointments"] == 3
        assert ov["completed_count"] == 1
        assert ov["rejected_count"] == 1
        assert ov["cancelled_count"] == 1

        # 10. Notifications: unread counts, mark read, cross-user denial
        notifs_a = client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert notifs_a.status_code == 200
        notif_items = notifs_a.json()["data"]["notifications"]
        notif_types = {n["notification_type"] for n in notif_items}
        assert {
            NotificationType.APPOINTMENT_CONFIRMED.value,
            NotificationType.APPOINTMENT_REMINDER.value,
            NotificationType.RESCHEDULE_REJECTED.value,
            NotificationType.RESCHEDULE_APPROVED.value,
            NotificationType.CONSULTATION_COMPLETED.value,
        }.issubset(notif_types)

        first_notif_id = notif_items[0]["id"]
        assert (
            client.post(
                f"/api/v1/notifications/{first_notif_id}/read",
                headers={"Authorization": f"Bearer {patient_b_token}"},
            ).status_code
            == 403
        )
        mark_one = client.post(
            f"/api/v1/notifications/{first_notif_id}/read",
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert mark_one.status_code == 200 and mark_one.json()["data"]["is_read"] is True

        mark_all = client.post(
            "/api/v1/notifications/read-all",
            headers={"Authorization": f"Bearer {patient_a_token}"},
        )
        assert mark_all.status_code == 200 and mark_all.json()["data"]["unread_count"] == 0

        # Delete availability entry cleanup test
        del_av = client.delete(
            f"/api/v1/appointments/availability/{win1_id}",
            headers={"Authorization": f"Bearer {doctor_token}"},
        )
        assert del_av.status_code == 200

        # 11. Audit events completeness
        with get_session_factory()() as db:
            events = {
                row.event_type
                for row in db.execute(select(AuditLog)).scalars().all()
            }
            expected_audit = {
                AuditEventType.DOCTOR_AVAILABILITY_CREATED.value,
                AuditEventType.DOCTOR_AVAILABILITY_UPDATED.value,
                AuditEventType.DOCTOR_AVAILABILITY_DELETED.value,
                AuditEventType.APPOINTMENT_CREATED.value,
                AuditEventType.APPOINTMENT_CONFIRMED.value,
                AuditEventType.APPOINTMENT_REJECTED.value,
                AuditEventType.APPOINTMENT_CANCELLED.value,
                AuditEventType.APPOINTMENT_RESCHEDULE_REQUESTED.value,
                AuditEventType.APPOINTMENT_RESCHEDULE_APPROVED.value,
                AuditEventType.APPOINTMENT_RESCHEDULE_REJECTED.value,
                AuditEventType.CONSULTATION_STARTED.value,
                AuditEventType.CONSULTATION_UPDATED.value,
                AuditEventType.CONSULTATION_COMPLETED.value,
                AuditEventType.APPOINTMENT_ACCESS_DENIED.value,
            }
            assert expected_audit.issubset(events)
    finally:
        engine.dispose()
        get_settings.cache_clear()
        reset_database_state()
