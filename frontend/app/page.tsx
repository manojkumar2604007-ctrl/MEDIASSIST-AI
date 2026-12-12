import {
  Activity,
  ArrowRight,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  Database,
  Eye,
  FileSearch,
  FileText,
  Layers,
  ScanEye,
  Shield,
  Sparkles,
  Stethoscope,
  UserCheck,
  Users,
} from "lucide-react";

import { SystemStatusCard } from "@/components/common/system-status";
import { Footer } from "@/components/layout/footer";
import { Navbar } from "@/components/layout/navbar";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const CORE_FEATURES = [
  {
    icon: FileText,
    title: "Eye Medical Records",
    description:
      "Longitudinal ophthalmic charts capturing ocular history, clinical notes, IOP measurements, and follow-up plans.",
  },
  {
    icon: Eye,
    title: "Fundus & Retinal Imaging",
    description:
      "Structured archival and clinical review workflows for retinal photographs and optic nerve head imaging.",
  },
  {
    icon: ScanEye,
    title: "OCT Scans & Reports",
    description:
      "Centralized storage and metadata indexing for macular and RNFL Optical Coherence Tomography reports.",
  },
  {
    icon: Activity,
    title: "Vision Test & Exam History",
    description:
      "Track visual acuity, refraction changes, slit-lamp findings, and visual field trends over time.",
  },
  {
    icon: Stethoscope,
    title: "Prescriptions & Care Plans",
    description:
      "Clinician-authored optical prescriptions, ophthalmic medication records, and clear patient instructions.",
  },
  {
    icon: CalendarClock,
    title: "Appointments & Collaboration",
    description:
      "Coordinated scheduling and shared clinical context between patients, optometrists, and ophthalmologists.",
  },
  {
    icon: BrainCircuit,
    title: "AI Document Intelligence",
    description:
      "OCR text extraction and structured summarization to help clinicians digest incoming referral letters and reports.",
  },
  {
    icon: FileSearch,
    title: "AI-Powered Record Retrieval",
    description:
      "Semantic vector search across patient eye-care history using pgvector embeddings for rapid chart review.",
  },
];

const USER_ROLES = [
  {
    role: "Patients",
    tag: "Personal Eye Health Access",
    icon: Users,
    accent: "bg-sky-50 text-sky-700 border-sky-200",
    summary:
      "View longitudinal eye medical records, prescriptions, vision test trends, imaging reports, and upcoming appointments in one clear portal.",
    highlights: [
      "Unified timeline of eye exams and prescriptions",
      "Easy access to OCT & fundus scan summaries",
      "Streamlined appointment preparation and follow-up",
    ],
  },
  {
    role: "Ophthalmologists & Optometrists",
    tag: "Clinician Support Workspace",
    icon: Stethoscope,
    accent: "bg-[#0f3460]/10 text-[#0f3460] border-[#0f3460]/20",
    summary:
      "Review complete patient ocular histories, inspect diagnostic imaging, query records semantically, and collaborate across eye-care specialties.",
    highlights: [
      "AI-assisted summarization of uploaded reports",
      "Semantic search across historical clinical notes",
      "Co-management workflows between optometry and ophthalmology",
    ],
  },
  {
    role: "Administrators",
    tag: "Clinic Operations & Governance",
    icon: UserCheck,
    accent: "bg-emerald-50 text-emerald-700 border-emerald-200",
    summary:
      "Oversee clinic onboarding, user role governance, appointment operations, and platform health across connected services.",
    highlights: [
      "Role-based access coordination and clinic setup",
      "Appointment and record workflow oversight",
      "System readiness and audit visibility",
    ],
  },
];

const STACK_LAYERS = [
  {
    layer: "Frontend Interface",
    icon: Layers,
    items: ["Next.js (App Router)", "React & TypeScript", "Tailwind CSS & shadcn/ui", "Lucide React Icons"],
  },
  {
    layer: "Backend API Service",
    icon: Shield,
    items: ["Python & FastAPI", "Uvicorn ASGI Server", "Pydantic v2 Schemas", "SQLAlchemy & Alembic"],
  },
  {
    layer: "Database & Vector Storage",
    icon: Database,
    items: ["Supabase PostgreSQL", "pgvector Extension", "Environment-Secured Config", "Supabase Storage Ready"],
  },
  {
    layer: "4 Fixed AI Model Slots",
    icon: Sparkles,
    items: [
      "Google Gemini Flash API (LLM)",
      "all-MiniLM-L6-v2 (Embeddings)",
      "Tesseract OCR (Text Extraction)",
      "Optional Validated Fundus Model",
    ],
  },
];

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <Navbar />

      <main className="flex-1">
        {/* Hero Section */}
        <section className="relative overflow-hidden border-b border-sky-100 bg-gradient-to-b from-sky-50/70 via-white to-white">
          <div
            className="pointer-events-none absolute -top-24 right-0 h-80 w-80 rounded-full bg-sky-100/60 blur-3xl"
            aria-hidden="true"
          />
          <div
            className="pointer-events-none absolute bottom-0 left-0 h-64 w-64 rounded-full bg-emerald-50/80 blur-3xl"
            aria-hidden="true"
          />

          <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:px-8 lg:py-24">
            <div className="space-y-6 lg:col-span-7">
              <div className="flex flex-wrap items-center gap-2.5">
                <Badge tone="blue" className="px-3 py-1">
                  Ophthalmology &amp; Eye Care Platform
                </Badge>
                <Badge tone="green" className="px-3 py-1">
                  Clinician Decision Support
                </Badge>
              </div>

              <h1 className="text-4xl font-bold tracking-tight text-[#0f2b4c] sm:text-5xl lg:text-[3.25rem] lg:leading-[1.12]">
                Connected Eye Care Records &amp;{" "}
                <span className="text-sky-600">AI-Assisted</span> Clinical Collaboration
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                MediAssist AI unifies longitudinal eye medical records, fundus and retinal
                images, OCT scans, vision test history, prescriptions, and appointments into
                a clean collaborative platform for patients, ophthalmologists, optometrists,
                and clinic administrators.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <a
                  href="#features"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-[#0f3460] px-6 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[#16447c]"
                >
                  Explore Capabilities
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </a>
                <a
                  href="#system-status"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-6 text-sm font-medium text-[#0f3460] transition-colors hover:bg-sky-100"
                >
                  Check API Connectivity
                </a>
              </div>

              <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200/80 bg-emerald-50/60 px-4 py-3 text-xs leading-relaxed text-emerald-950">
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                  aria-hidden="true"
                />
                <span>
                  <strong>Clinical Safety Scope:</strong> Built for structured eye-care
                  record management and clinician support—never autonomous medical diagnosis
                  or autonomous prescribing.
                </span>
              </div>
            </div>

            <div id="system-status" className="lg:col-span-5">
              <SystemStatusCard />
            </div>
          </div>
        </section>

        {/* Project Description */}
        <section id="overview" className="border-b border-slate-100 bg-white py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:items-center">
              <div className="space-y-4 lg:col-span-5">
                <Badge tone="darkBlue">Project Foundation</Badge>
                <h2 className="text-3xl font-bold tracking-tight text-[#0f2b4c]">
                  Purpose-Built Architecture for Modern Ophthalmology
                </h2>
                <p className="text-base leading-relaxed text-slate-600">
                  Eye-care teams frequently work across fragmented imaging exports, scanned
                  referral letters, refraction histories, and clinic notes. MediAssist AI
                  establishes a unified, modular foundation that organizes clinical eye data
                  and prepares it for fast, trustworthy retrieval.
                </p>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-7">
                <Card className="border-sky-100 bg-sky-50/40">
                  <CardHeader>
                    <CardTitle className="text-base">Longitudinal Ocular Context</CardTitle>
                    <CardDescription>
                      Keep refraction measurements, exam findings, OCT scans, and fundus
                      photography linked in a structured patient timeline.
                    </CardDescription>
                  </CardHeader>
                </Card>

                <Card className="border-emerald-100 bg-emerald-50/40">
                  <CardHeader>
                    <CardTitle className="text-base">Assistive Document Intelligence</CardTitle>
                    <CardDescription>
                      Combine Tesseract OCR, semantic embeddings, and Gemini Flash to
                      surface relevant history while clinicians remain in full control.
                    </CardDescription>
                  </CardHeader>
                </Card>

                <Card className="border-slate-200/80">
                  <CardHeader>
                    <CardTitle className="text-base">Modular Phase-Based Delivery</CardTitle>
                    <CardDescription>
                      Phase 1 establishes the Next.js frontend, FastAPI service layer,
                      CORS-safe communication, and Supabase PostgreSQL readiness.
                    </CardDescription>
                  </CardHeader>
                </Card>

                <Card className="border-slate-200/80">
                  <CardHeader>
                    <CardTitle className="text-base">Free-Tier Friendly &amp; Portable</CardTitle>
                    <CardDescription>
                      Designed for clean deployment on Vercel, Render, and Supabase without
                      Docker, Kubernetes, or unnecessary microservice overhead.
                    </CardDescription>
                  </CardHeader>
                </Card>
              </div>
            </div>
          </div>
        </section>

        {/* Main Features Section */}
        <section id="features" className="border-b border-slate-100 bg-slate-50/60 py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mx-auto max-w-2xl text-center">
              <Badge tone="blue">Platform Capabilities</Badge>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#0f2b4c] sm:text-4xl">
                Comprehensive Eye Care Management Modules
              </h2>
              <p className="mt-3 text-base text-slate-600">
                Core capabilities planned across the MediAssist AI platform roadmap, built
                on top of the Phase 1 foundation.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {CORE_FEATURES.map((feature) => {
                const Icon = feature.icon;
                return (
                  <Card
                    key={feature.title}
                    className="border-slate-200/80 transition-shadow hover:shadow-md hover:shadow-sky-950/5"
                  >
                    <CardHeader className="space-y-3">
                      <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-50 text-[#0f3460] ring-1 ring-sky-200/70">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <CardTitle className="text-base">{feature.title}</CardTitle>
                      <CardDescription>{feature.description}</CardDescription>
                    </CardHeader>
                  </Card>
                );
              })}
            </div>
          </div>
        </section>

        {/* Patient, Doctor, and Admin Introduction */}
        <section id="roles" className="border-b border-slate-100 bg-white py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mx-auto max-w-2xl text-center">
              <Badge tone="green">Collaborative Care Ecosystem</Badge>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#0f2b4c] sm:text-4xl">
                Designed for Every Role in Eye Care
              </h2>
              <p className="mt-3 text-base text-slate-600">
                Role-specific portals and authentication will be introduced in upcoming
                phases; below is how each group interacts within MediAssist AI.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-3">
              {USER_ROLES.map((item) => {
                const Icon = item.icon;
                return (
                  <Card key={item.role} className="flex flex-col justify-between border-slate-200/90">
                    <CardHeader className="space-y-3">
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={`inline-flex h-11 w-11 items-center justify-center rounded-xl border ${item.accent}`}
                        >
                          <Icon className="h-5 w-5" aria-hidden="true" />
                        </span>
                        <Badge tone="neutral">{item.tag}</Badge>
                      </div>
                      <CardTitle className="text-xl">{item.role}</CardTitle>
                      <CardDescription>{item.summary}</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <ul className="space-y-2.5 border-t border-slate-100 pt-4">
                        {item.highlights.map((highlight) => (
                          <li
                            key={highlight}
                            className="flex items-start gap-2 text-sm text-slate-700"
                          >
                            <CheckCircle2
                              className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                              aria-hidden="true"
                            />
                            <span>{highlight}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          </div>
        </section>

        {/* Technology Overview */}
        <section id="technology" className="bg-gradient-to-b from-white to-sky-50/50 py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mx-auto max-w-2xl text-center">
              <Badge tone="darkBlue">Fixed Architecture Stack</Badge>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#0f2b4c] sm:text-4xl">
                Clean Full-Stack &amp; AI Foundation
              </h2>
              <p className="mt-3 text-base text-slate-600">
                Built with strictly validated technologies and four dedicated AI engine slots
                to keep complexity low and clinical maintainability high.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {STACK_LAYERS.map((stack) => {
                const Icon = stack.icon;
                return (
                  <Card key={stack.layer} className="border-sky-100 bg-white">
                    <CardHeader className="space-y-2 pb-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#0f3460] text-white">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <CardTitle className="text-base">{stack.layer}</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ul className="space-y-2 text-sm text-slate-600">
                        {stack.items.map((entry) => (
                          <li key={entry} className="flex items-center gap-2">
                            <span className="h-1.5 w-1.5 rounded-full bg-sky-500" />
                            <span>{entry}</span>
                          </li>
                        ))}
                      </ul>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
