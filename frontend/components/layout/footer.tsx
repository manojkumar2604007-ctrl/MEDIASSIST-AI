import { BrandLogo } from "@/components/common/brand-logo";

export function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-slate-50/80">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-3">
          <div className="space-y-3">
            <BrandLogo />
            <p className="max-w-sm text-sm leading-relaxed text-slate-600">
              AI-Powered Ophthalmology &amp; Eye Care Collaboration Platform built for
              structured eye-care records, diagnostic imaging collaboration, and clinician
              support.
            </p>
          </div>

          <div className="space-y-3">
            <h4 className="text-sm font-semibold text-[#0f2b4c]">Platform Sections</h4>
            <ul className="space-y-2 text-sm text-slate-600">
              <li>
                <a href="#overview" className="hover:text-[#0f3460]">
                  Project Overview
                </a>
              </li>
              <li>
                <a href="#features" className="hover:text-[#0f3460]">
                  Ophthalmology Capabilities
                </a>
              </li>
              <li>
                <a href="#roles" className="hover:text-[#0f3460]">
                  Patients, Clinicians &amp; Admins
                </a>
              </li>
              <li>
                <a href="#technology" className="hover:text-[#0f3460]">
                  Architecture &amp; AI Slots
                </a>
              </li>
            </ul>
          </div>

          <div className="space-y-3">
            <h4 className="text-sm font-semibold text-[#0f2b4c]">Clinical Governance Notice</h4>
            <p className="rounded-xl border border-sky-200/80 bg-white p-3.5 text-xs leading-relaxed text-slate-600">
              MediAssist AI is designed exclusively for eye-care record management,
              document intelligence, and clinician workflow support. It does not perform
              autonomous medical diagnosis or independent prescribing.
            </p>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-slate-200 pt-6 text-xs text-slate-500 sm:flex-row sm:items-center">
          <p>© {new Date().getFullYear()} MediAssist AI. Phase 1 Foundation Architecture.</p>
          <p>Next.js · FastAPI · Supabase PostgreSQL &amp; pgvector</p>
        </div>
      </div>
    </footer>
  );
}
