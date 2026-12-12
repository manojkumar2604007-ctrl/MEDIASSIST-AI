# MediAssist AI

**AI-Powered Ophthalmology & Eye Care Collaboration Platform**

MediAssist AI is a specialized healthcare record management and clinician support platform connecting patients, ophthalmologists, optometrists, and clinic administrators around longitudinal eye-care data.

> **Clinical Scope Notice:** MediAssist AI is intended strictly for eye-care record management, document intelligence, and clinician workflow support. It does not perform autonomous medical diagnosis or independent prescribing.

---

## 1. Project Introduction

Eye-care workflows generate diverse clinical records—refraction and visual acuity histories, fundus and retinal photographs, Optical Coherence Tomography (OCT) scans, prescriptions, examination notes, and referral documents. MediAssist AI unifies these records in a clean, collaborative web platform supported by structured AI pipelines.

**Current Status:** Phase 8 (RAG & Gemini AI Assistant) is implemented on top of Phases 1–7. Fundus AI classification (Phase 9), appointments, and prescriptions belong to future phases.

---

## 2. Project Objectives

- Centralize longitudinal eye medical records, fundus/retinal imaging, OCT reports, vision test histories, prescriptions, eye exam notes, and appointments.
- Enable seamless collaboration between patients, ophthalmologists/optometrists, and administrators.
- Prepare a clean foundation for AI-assisted document intelligence (OCR + LLM summarization) and semantic record retrieval (`pgvector` embeddings).
- Keep infrastructure simple, modular, and free-tier-compatible (no Docker, no Kubernetes, no paid database services).

---

## 3. Main User Roles

1. **Patients**: View longitudinal eye records, prescriptions, vision test trends, imaging summaries, and upcoming appointments.
2. **Ophthalmologists & Optometrists**: Review patient ocular histories, inspect diagnostic reports, query records semantically, and co-manage care.
3. **Administrators**: Manage clinic onboarding, role governance, scheduling operations, and platform health visibility.

---

## 4. Technology Stack

### Frontend
- **Next.js** (App Router) & **React**
- **TypeScript**
- **Tailwind CSS** & **shadcn/ui** component patterns
- **Lucide React** icons

### Backend
- **Python 3.12+** & **FastAPI**
- **Uvicorn** ASGI server
- **Pydantic v2** & **pydantic-settings**
- **SQLAlchemy 2.0** & **Alembic**

### Database & Storage
- **Supabase PostgreSQL**
- **pgvector** extension (for semantic embeddings in later phases)
- **Supabase Storage** (for clinical images/documents in later phases)

### AI – Maximum Four Fixed Model/Engine Slots
1. **Google Gemini Flash API** — LLM summarization & clinician Q&A support
2. **all-MiniLM-L6-v2** — Text embeddings for record retrieval
3. **Tesseract OCR** — Document text extraction
4. **One optional validated fundus image model** — Optional retinal image support

---

## 5. System Architecture

- **Frontend (`frontend/`)**: Next.js application serving the UI and communicating over HTTPS/JSON with the FastAPI backend via `NEXT_PUBLIC_API_URL` (`frontend/services/api.ts`).
- **Backend (`backend/`)**: FastAPI REST service under `/api/v1` handling configuration, CORS, structured responses, exception handling, and health/readiness endpoints.
- **Database**: Supabase PostgreSQL accessed from the backend via SQLAlchemy + `psycopg` and managed with Alembic migrations. Private keys (`DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`, `SECRET_KEY`) remain strictly server-side.

See [docs/architecture.md](docs/architecture.md) for detailed architecture diagrams and communication flows.

---

## 6. Project Directory Structure

```text
mediassist-ai/
├── frontend/
│   ├── app/                  # Next.js App Router pages, layout, global styles, favicon
│   ├── components/
│   │   ├── ui/               # Reusable UI primitives (Button, Card, Badge)
│   │   ├── layout/           # Navbar and Footer
│   │   └── common/           # BrandLogo and SystemStatusCard
│   ├── hooks/                # Custom React hooks (useBackendHealth)
│   ├── lib/                  # Shared utilities (cn)
│   ├── services/             # Reusable API client (api.ts)
│   ├── types/                # TypeScript API & domain interfaces
│   ├── public/               # Static brand assets
│   ├── .env.example
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/              # Versioned API routers (/api/v1)
│   │   ├── core/             # Settings, logging, database engine, exceptions
│   │   ├── models/           # SQLAlchemy ORM Base (tables added in Phase 2+)
│   │   ├── schemas/          # Pydantic v2 request/response models
│   │   ├── services/         # System info & database health check services
│   │   ├── repositories/     # Data repositories (Phase 2+)
│   │   ├── ai/               # AI model slot integrations (Phase 2+)
│   │   ├── utils/            # Backend helpers
│   │   └── main.py           # FastAPI application entrypoint
│   ├── migrations/           # Alembic migration environment & versions
│   ├── tests/                # Pytest API & database configuration tests
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   └── architecture.md
├── .gitignore
└── README.md
```

---

## 7. Installation Instructions

### Prerequisites
- **Node.js** 20+ and **npm**
- **Python** 3.12+ with `venv` and `pip`
- A free-tier **Supabase** project (optional in Phase 1; required for live DB checks and Phase 2+)

---

## 8. Frontend Setup

```powershell
cd frontend
copy .env.example .env.local
npm install
```

---

## 9. Backend Setup

```powershell
cd backend
copy .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 10. Database Setup (Supabase PostgreSQL + pgvector)

1. Create a free-tier project on [Supabase](https://supabase.com/).
2. In Supabase SQL Editor (when ready for Phase 2+ schemas), ensure `pgvector` is enabled:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Copy your Supabase PostgreSQL connection string (Settings → Database → Connection string) into `backend/.env` as `DATABASE_URL`.
4. Copy your Supabase Project URL and `service_role` key into `backend/.env` (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`). Never expose `SUPABASE_SERVICE_ROLE_KEY` to the frontend.
5. In **Supabase Storage**, create two **private** (non-public) buckets:
   - `profile-images` (for patient/doctor profile pictures up to 2 MB)
   - `doctor-verification-documents` (for doctor verification certificates up to 5 MB)
6. Note: `backend/app/core/database.py` automatically normalizes `postgres://` or `postgresql://` URLs to `postgresql+psycopg://` and enables `sslmode=require` for remote hosts.
7. Run Alembic migrations:
   ```powershell
   cd backend
   alembic upgrade head
   ```

---

## 11. Environment Configuration

### `frontend/.env.example`
- `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1`
- `NEXT_PUBLIC_SUPABASE_URL=`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY=`

### `backend/.env.example`
- `APP_NAME=MediAssist AI`
- `APP_ENV=development`
- `DATABASE_URL=`
- `SUPABASE_URL=`
- `SUPABASE_SERVICE_ROLE_KEY=`
- `SUPABASE_PROFILE_IMAGES_BUCKET=profile-images`
- `SUPABASE_VERIFICATION_BUCKET=doctor-verification-documents`
- `SUPABASE_FUNDUS_BUCKET=fundus-images`
- `SUPABASE_OCT_BUCKET=oct-records`
- `SUPABASE_MEDICAL_DOCUMENTS_BUCKET=medical-documents`
- `TESSERACT_CMD=`
- `OCR_DEFAULT_LANGUAGE=eng`
- `GEMINI_API_KEY=`
- `GEMINI_MODEL=gemini-2.5-flash`
- `GEMINI_TIMEOUT_SECONDS=20`
- `GEMINI_MAX_RETRIES=2`
- `EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2`
- `EMBEDDING_DIMENSION=384`
- `RAG_CHUNK_SIZE=700`
- `RAG_CHUNK_OVERLAP=100`
- `RAG_TOP_K=5`
- `FUNDUS_AI_MODEL_NAME=pamixsun/swinv2_tiny_for_glaucoma_classification`
- `FUNDUS_AI_MODEL_VERSION=a25a03d9ff23d6fbaf6cd7a329373253f4671c63`
- `FUNDUS_AI_MODEL_PATH=`
- `FUNDUS_AI_DEVICE=auto`
- `FUNDUS_AI_PREPROCESSING_VERSION=swinv2-512-rgb-v1`
- `FUNDUS_AI_LOCAL_FILES_ONLY=false`
- `APP_TIMEZONE=Asia/Kolkata`
- `DEFAULT_APPOINTMENT_DURATION_MINUTES=30`
- `APPOINTMENT_CANCELLATION_MIN_NOTICE_HOURS=0`
- `JWT_SECRET_KEY=`
- `JWT_ALGORITHM=HS256`
- `ACCESS_TOKEN_EXPIRE_MINUTES=15`
- `REFRESH_TOKEN_EXPIRE_DAYS=7`
- `FRONTEND_URL=http://localhost:3000`
- `COOKIE_SECURE=false`
- `COOKIE_SAMESITE=lax`
- `SECRET_KEY=`

Never commit `.env` or `.env.local` files.

### Provisioning the First Administrator Account

Public administrator registration is disabled. Use the backend CLI script to provision an admin user securely (passwords are read hidden via `getpass` and hashed with Argon2id):

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.cli.create_admin --email admin@clinic.org --full-name "Clinic Admin"
```

### Tesseract OCR Setup (Phase 7 – Scanned PDFs & Image OCR)

Digital PDF text extraction (`PyMuPDF`) works with no external binaries. To enable OCR for scanned PDFs and image uploads:

- **Windows (Local Development)**:
  1. Install Tesseract OCR (for example `winget install UB-Mannheim.TesseractOCR` or the UB Mannheim installer) with English (`eng`) language data.
  2. Add `C:\Program Files\Tesseract-OCR` to system `PATH`, or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `backend/.env`.
### Render Free Tier, pgvector & AI Considerations (Phase 8)

- **pgvector on Supabase PostgreSQL**: Migration `20261212_0007_phase8_rag_ai_assistant.py` runs `CREATE EXTENSION IF NOT EXISTS vector`, defines `embedding vector(384)` for `sentence-transformers/all-MiniLM-L6-v2`, and creates an HNSW cosine index (`vector_cosine_ops`).
- **Lazy CPU Embedding Loading**: `LocalEmbeddingService` loads `sentence-transformers/all-MiniLM-L6-v2` lazily on CPU once per process to fit free-tier memory constraints without GPU requirements. On Render Free (512 MB RAM), cold starts and model weights consume most available memory; concurrent heavy requests are bounded cleanly via `OCR_MAX_CONCURRENT_JOBS` and `AI_RATE_LIMIT_REQUESTS`.
- **Verification Scope**: Local SQLite tests verify schema creation and patient-filtered similarity search fallback; live `pgvector` operator (`<=>`) and HNSW indexing require a PostgreSQL database with the `vector` extension enabled (`alembic upgrade head` against Supabase `DATABASE_URL`).

### Local Fundus AI Model & Limitations (Phase 9)

- **Selected Model**: `pamixsun/swinv2_tiny_for_glaucoma_classification` (`Swinv2ForImageClassification`, revision `a25a03d9ff23d6fbaf6cd7a329373253f4671c63`, **Apache-2.0**, `105.24 MB` `model.safetensors`), fine-tuned on the **REFUGE Challenge Dataset** (`Non-glaucoma`, `Glaucoma`).
- **Execution**: Lazy CPU-compatible inference (`512x512` RGB bicubic normalization, `swinv2-512-rgb-v1`) executed exclusively on the backend (`LOCAL_BACKEND_INFERENCE`) without transmitting fundus images to Gemini or external inference APIs.
- **Clinical Limitations**: Model card does not report standalone numerical sensitivity/specificity/AUC figures, covers only binary glaucoma screening on fundus photographs, and outputs are explicitly flagged `AI MODEL PREDICTION – NOT A CONFIRMED DIAGNOSIS` for clinician review only.

### Appointments, Timezones & Render Free Reminders (Phase 10)

- **Timezone Normalization**: All `start_datetime`, `end_datetime`, and audit timestamps persist in UTC while schedule windows and slot generation compute in `APP_TIMEZONE=Asia/Kolkata` (`zoneinfo.ZoneInfo`).
- **Database-Backed Notifications & Reminders**: Booking, approval, rejection, cancellation, reschedule, consultation completion, and reminders persist cleanly in PostgreSQL (`notifications`). Automated wall-clock background reminder delivery cannot be guaranteed across Render Free dyno sleeps; explicit persistent DB notifications and operational reminders remain available across restarts.

---

## 12. Local Development Commands

### Start Backend (Terminal 1)
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```
- API root: `http://localhost:8000/`
- Health check: `http://localhost:8000/health`
- API v1 health: `http://localhost:8000/api/v1/health`
- System info: `http://localhost:8000/api/v1/system/info`
- Swagger docs: `http://localhost:8000/docs`

### Start Frontend (Terminal 2)
```powershell
cd frontend
npm run dev
```
- Landing page: `http://localhost:3000`

### Verification Commands
```powershell
# Frontend checks
cd frontend
npm run typecheck
npm run lint
npm run build

# Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 13. Deployment Strategy

- **Frontend → Vercel**: Connect GitHub repository (`frontend/` root directory), configure `NEXT_PUBLIC_API_URL` pointing to the deployed Render API URL.
- **Backend → Render**: Deploy Python Web Service (`backend/` root directory) using `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, configure private environment variables (`DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY`, `FRONTEND_URL`, `SECRET_KEY`).
- **Database & Storage → Supabase**: Managed PostgreSQL with `pgvector` and object storage buckets.

---

## 14. Development Roadmap

- **Phase 1 (Completed)**: Project foundation, Next.js landing page, FastAPI core & health endpoints, frontend-backend connectivity, Supabase PostgreSQL & Alembic readiness, documentation.
- **Phase 2 (Completed)**: Argon2id password security, JWT access tokens + rotating HttpOnly refresh cookies, CSRF protection, RBAC (`patient`, `doctor`, `admin`), admin provisioning CLI, Alembic migration (`users`, `refresh_sessions`, `doctor_auth_profiles`), Next.js auth pages & protected route placeholders.
- **Phase 3 (Completed)**: Patient & doctor profile models (`patient_profiles`, `doctor_profiles`), Alembic migration `20261211_0002`, backend profile CRUD & completion calculation, private Supabase Storage profile picture management (`profile-images`), full Patient, Doctor, and Admin dashboards.
- **Phase 4 (Completed)**: Doctor credential verification workflow (`doctor_verification_applications`, `doctor_verification_documents` in private `doctor-verification-documents` bucket), Admin Verification Center & Audit Log Viewer, Patient Consent Management (`patient_consents` with scopes, expiration, revocation), `check_patient_consent()` authorization service, and append-only `audit_logs`.
- **Phase 5 (Completed)**: Eye Medical Record Management (`patient_eye_medical_histories`, `eye_medical_encounters`, `eye_examination_records`, `eye_diagnoses`, `eye_medical_record_versions` via migration `20261211_0004`), strict `EYE_MEDICAL_RECORDS` consent enforcement (`check_patient_consent()`), immutable finalized record versioning & amendment workflow, Patient Consultation Timeline & Eye History UI, Doctor Consented Patient Medical Records workspace, and clinical audit logging without PHI leakage.
- **Phase 6 (Completed)**: Fundus Imaging (`fundus_images` in private `fundus-images` bucket with JPG/PNG/TIFF magic-byte & Pillow dimension inspection and zoom/fullscreen viewer), OCT Management (`oct_records` in private `oct-records` bucket with scan images + PDF reports), Vision Test Management (`vision_tests` with verbatim visual acuity storage and chronological comparison), strict `FUNDUS_IMAGES` / `OCT_REPORTS` / `VISION_TESTS` consent scope enforcement via migration `20261211_0005`, and clinical audit logging.
- **Phase 7 (Completed)**: Medical Document Upload & OCR Processing (`medical_documents`, `document_ocr_jobs`, `document_extracted_text`, `document_extracted_fields` via migration `20261211_0006` and private `medical-documents` bucket), database-backed OCR job management with stale recovery and bounded retries, PyMuPDF digital PDF extraction, Tesseract OCR fallback, deterministic unverified candidate field extraction, Clinician Document Review Center, Patient Medical Documents dashboard, and non-PHI audit logging.
- **Phase 8 (Current — Completed)**: RAG & Gemini AI Assistant (`patient_ai_consents`, `medical_document_chunks` with `vector(384)`, `rag_indexing_jobs`, `ai_conversations`, `ai_messages`, `ai_message_sources` via migration `20261212_0007`), CPU-compatible lazy `all-MiniLM-L6-v2` embeddings, deterministic chunking, patient-scoped DB similarity search, Google `google-genai` Gemini Flash grounded generation with untrusted-evidence prompt delimiters, independent patient AI opt-in consent, and AI Eye Assistant UI for patients and consented doctors.
- **Phase 9+**: Optional fundus AI model support, appointments, and prescriptions.
