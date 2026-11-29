import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export type BadgeTone = "navy" | "emerald" | "gold" | "neutral" | "danger" | "warning";

const tones: Record<BadgeTone, string> = {
  navy: "bg-navy-800 text-white",
  emerald: "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200",
  gold: "bg-gold-500 text-navy-900",
  neutral: "bg-surface text-muted ring-1 ring-line",
  danger: "bg-danger-soft text-danger ring-1 ring-danger/20",
  warning: "bg-warning-soft text-warning ring-1 ring-warning/20",
};

export function Badge({ tone = "neutral", icon, children, className }: { tone?: BadgeTone; icon?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold", tones[tone], className)}>
      {icon}
      {children}
    </span>
  );
}
