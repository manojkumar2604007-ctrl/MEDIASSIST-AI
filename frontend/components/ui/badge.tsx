import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeStyles = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors",
  {
    variants: {
      tone: {
        blue: "border-sky-200 bg-sky-50 text-sky-900",
        darkBlue: "border-[#0f3460]/20 bg-[#0f3460]/10 text-[#0f3460]",
        green: "border-emerald-200 bg-emerald-50 text-emerald-800",
        amber: "border-amber-200 bg-amber-50 text-amber-800",
        red: "border-rose-200 bg-rose-50 text-rose-800",
        neutral: "border-slate-200 bg-slate-50 text-slate-700",
      },
    },
    defaultVariants: {
      tone: "blue",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeStyles> {}

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badgeStyles({ tone }), className)} {...props} />;
}
