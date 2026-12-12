import { Eye } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";

interface BrandLogoProps {
  className?: string;
  subtitle?: string;
}

export function BrandLogo({ className, subtitle = "Ophthalmology Collaboration" }: BrandLogoProps) {
  return (
    <Link
      href="/"
      className={cn(
        "group inline-flex items-center gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 rounded-lg",
        className
      )}
    >
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#0f3460] via-[#175091] to-[#0284c7] text-white shadow-sm ring-1 ring-sky-200/60 transition-transform group-hover:scale-[1.03]">
        <Eye className="h-5 w-5" aria-hidden="true" />
      </span>
      <span className="flex flex-col leading-tight">
        <span className="text-lg font-bold tracking-tight text-[#0f2b4c]">
          MediAssist <span className="text-sky-600">AI</span>
        </span>
        {subtitle ? (
          <span className="text-[11px] font-medium tracking-wide text-slate-500 uppercase">
            {subtitle}
          </span>
        ) : null}
      </span>
    </Link>
  );
}
