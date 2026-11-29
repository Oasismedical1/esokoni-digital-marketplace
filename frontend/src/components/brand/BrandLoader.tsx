import { Search } from "lucide-react";

import { Mark } from "./Logo";

/**
 * ESOKONI loading sign: the logo with a magnifying glass circling it, as if searching.
 * Phones set to "reduce motion" see the logo without movement.
 */
export function BrandLoader({ label = "Loading", showLabel = true, className = "" }: { label?: string; showLabel?: boolean; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={`flex flex-col items-center justify-center gap-3 ${className}`}>
      <div className="relative size-24">
        <span className="absolute inset-0 rounded-full border-4 border-emerald-100" aria-hidden="true" />
        <span
          className="absolute inset-0 animate-spin rounded-full border-4 border-transparent border-t-emerald-600 [animation-duration:1.2s] motion-reduce:animate-none"
          aria-hidden="true"
        />
        <span className="absolute inset-0 animate-spin [animation-duration:2.4s] motion-reduce:animate-none" aria-hidden="true">
          <span className="absolute -top-1 left-1/2 grid size-8 -translate-x-1/2 place-items-center rounded-full bg-gold-500 text-navy-800 shadow-card ring-2 ring-white">
            <Search className="size-4" strokeWidth={3} />
          </span>
        </span>
        <span className="absolute inset-4 grid place-items-center rounded-full bg-white shadow-card">
          <Mark className="size-11" />
        </span>
      </div>
      {showLabel ? <p className="text-sm font-semibold text-navy-800">{label}…</p> : <span className="sr-only">{label}</span>}
    </div>
  );
}
