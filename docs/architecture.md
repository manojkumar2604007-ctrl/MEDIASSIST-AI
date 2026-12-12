# MediAssist AI – System Architecture (Phase 1)

## 1. Architectural Overview

MediAssist AI follows a clean, three-tier modular architecture designed for free-tier cloud deployment without container orchestration overhead:

- **Presentation Tier (Next.js / React / TypeScript)** — Hosted on Vercel
- **Application & AI Orchestration Tier (FastAPI / Python)** — Hosted on Render
- **Data & Storage Tier (Supabase PostgreSQL + pgvector + Storage)** — Hosted on Supabase

```mermaid
flowchart LR
    User["Patient / Clinician / Admin Browser"] -->|"HTTPS"| FE["Next.js Frontend (Vercel)"]
    FE -->|"REST JSON via NEXT_PUBLIC_API_URL"| BE["FastAPI Backend (Render)"]
    BE -->|"SQLAlchemy + psycopg (SSL)"| DB["Supabase PostgreSQL + pgvector"]
    BE -.->|"Phase 2+ Document & Image Storage"| Storage["Supabase Storage"]
    BE -.->|"Phase 2+ AI Slots"| AI["Gemini Flash / MiniLM / Tesseract / Optional Fundus Model"]
```

---

## 2. Frontend-to-Backend Communication

1. The frontend reads `NEXT_PUBLIC_API_URL` (defaulting to `http://localhost:8000/api/v1` in local development).
2. All HTTP requests pass through `frontend/services/api.ts`, which provides:
   - Request timeout protection (`AbortController`, 5-second default)
   - `cache: "no-store"` for live health probes
   - Structured classification of network errors, timeouts, unavailable backends (`5xx`), and HTTP errors (`4xx`)
3. On the landing page, `SystemStatusCard` (`frontend/components/common/system-status.tsx`) uses `useBackendHealth()` to query `GET /api/v1/health` and display:
   - Backend reachability (`Connected` vs `Timed Out` / `Unavailable`)
   - API version & service name
   - Supabase PostgreSQL configuration/connectivity status reported safely by the backend

---

## 3. Backend Internal Structure

`backend/app/` separates responsibilities cleanly:

- `core/config.py`: `pydantic-settings` configuration with CORS origin parsing and Postgres URL normalization (`postgres://` / `postgresql://` → `postgresql+psycopg://`).
- `core/logging.py`: Standardized console logging.
- `core/exceptions.py`: Global exception handlers converting `AppError`, `HTTPException`, `RequestValidationError`, and unexpected errors into uniform JSON error envelopes without leaking stack traces or secrets.
- `core/database.py`: Lazy SQLAlchemy engine & session factory initialization with `pool_pre_ping=True`, `connect_timeout=5`, and automatic `sslmode=require` for non-local hosts.
- `schemas/system.py`: Typed Pydantic v2 response models (`ApiResponse[T]`, `HealthData`, `ApiV1HealthData`, `SystemInfoData`, `DatabaseHealthStatus`).
- `services/database_health.py`: Safe connectivity probe executing `SELECT 1` and checking whether the `vector` (`pgvector`) extension is installed, catching SQLAlchemy errors without exposing connection credentials.
- `api/v1/`: Versioned endpoints mounted at `/api/v1`.

### Phase 1 Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Root application metadata and entry links |
| `GET` | `/health` | Backend service and database health status |
| `GET` | `/api/v1/health` | Versioned API health status |
| `GET` | `/api/v1/system/info` | Non-sensitive configuration & integration flags |
| `GET` | `/docs` | Interactive OpenAPI / Swagger UI |

---

## 4. Database & Migration Strategy

- **Phase 2 & Phase 3 Tables**:
  - `users`, `refresh_sessions`, `doctor_auth_profiles` (Migration `20261211_0001`).
  - `patient_profiles` and `doctor_profiles` (Migration `20261211_0002`) with 1:1 unique FKs to `users.id`, dynamic backend-calculated `profile_completion_percentage`, and private `profile_image_key` references to Supabase Storage bucket `profile-images` (served via short-lived signed URLs).
  - `doctor_verification_applications`, `doctor_verification_documents`, `patient_consents`, and `audit_logs` (Migration `20261211_0003`) for doctor credential review, explicit scoped/expiring patient consent management, `check_patient_consent()` enforcement, and append-only security auditing.
  - `patient_eye_medical_histories`, `eye_medical_encounters`, `eye_examination_records`, `eye_diagnoses`, and `eye_medical_record_versions` (Migration `20261211_0004`) separating self-reported patient history from clinician-authored encounters, nullable eye examination findings, clinician diagnoses, and immutable finalized/amended clinical record version snapshots gated by `check_patient_consent(..., ConsentScope.EYE_MEDICAL_RECORDS)`.
  - `fundus_images`, `oct_records`, and `vision_tests` (Migration `20261211_0005`) backed by private Supabase Storage buckets (`fundus-images`, `oct-records`), Pillow header/dimension validation, PDF report validation, short-lived signed URLs, and scope-locked enforcement for `FUNDUS_IMAGES`, `OCT_REPORTS`, and `VISION_TESTS`.
  - `medical_documents`, `document_ocr_jobs`, `document_extracted_text`, and `document_extracted_fields` (Migration `20261211_0006`) backed by private `medical-documents` bucket, PyMuPDF digital PDF extraction with Tesseract OCR fallback, deterministic regex candidate field extraction (never auto-populating clinical encounters), DB-persisted retryable OCR jobs, and consent-scoped clinician field review.
  - `patient_ai_consents`, `medical_document_chunks` (`vector(384)` on Supabase PostgreSQL via `CREATE EXTENSION IF NOT EXISTS vector` + HNSW cosine index), `rag_indexing_jobs`, `ai_conversations`, `ai_messages`, and `ai_message_sources` (Migration `20261212_0007`) implementing patient opt-in AI consent, local 384-d `all-MiniLM-L6-v2` embeddings, patient-scoped DB similarity retrieval, and `google-genai` Gemini Flash answers with mandatory source citations and prompt-injection delimiters.
  - `fundus_ai_analyses`, `fundus_ai_predictions`, and `fundus_ai_reviews` (Migration `20261212_0008`) executing local CPU-compatible `pamixsun/swinv2_tiny_for_glaucoma_classification` inference (`swinv2-512-rgb-v1`, `Apache-2.0`) gated by `FUNDUS_IMAGES` consent and verified doctor status, preserving immutable model outputs separately from clinician review decisions.
  - `doctor_availability`, `doctor_availability_exceptions`, `appointments`, `appointment_reschedule_requests`, `consultations`, and `notifications` (Migration `20261212_0009`) providing `Asia/Kolkata` authoritative backend slot generation, partial unique active-slot protection (`uq_appointments_doctor_active_slot`) + PostgreSQL `SELECT ... FOR UPDATE` locking, request-based rescheduling, privacy-enforced clinician consultation notes, and persistent in-app notifications.
- **Migrations**: `backend/migrations/env.py` configures Alembic to read `DATABASE_URL` dynamically from `app.core.config.get_settings()`, ensuring database credentials are never stored in `alembic.ini` or version control.
- **Unconfigured Fallback**: When `DATABASE_URL` is empty, health endpoints report `database.status = "not_configured"` while DB-dependent auth endpoints return `503 DATABASE_NOT_CONFIGURED`.

---

## 5. Authentication, RBAC & Security Boundaries

- **Password Hashing**: Argon2id via `pwdlib[argon2]`, enforcing 10–128 character lengths.
- **Access & Refresh Tokens**: Short-lived signed JWT access tokens (15m, `type="access"`, stored in React memory only) paired with rotating 7-day JWT refresh tokens (`type="refresh"`, stored as `HttpOnly` cookies and SHA-256 hashed in `refresh_sessions`).
- **Token Reuse Detection**: Presenting a previously rotated/revoked refresh token immediately revokes the entire `family_id` in PostgreSQL.
- **CSRF Protection**: Credentialed cookie endpoints (`POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`) validate request `Origin` against `cors_origins` and verify `X-CSRF-Token` against the `mediassist_csrf_token` cookie in constant time.
- **Authoritative RBAC**: `get_current_user()`, `require_patient`, `require_doctor`, and `require_admin` load the user record and role directly from PostgreSQL on every protected request and reject suspended/disabled accounts with HTTP 403.
- **Frontend-safe variables**: Only `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_ANON_KEY` may exist in frontend configuration.
- **Backend-only secrets**: `DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`, `JWT_SECRET_KEY`, and `SECRET_KEY` reside exclusively in `backend/.env` (or Render environment variables).
- **CORS**: Explicitly restricted via `FRONTEND_URL` (plus `http://localhost:3000` / `http://127.0.0.1:3000` when `APP_ENV=development`), with `allow_credentials=True` and no wildcard origins.
