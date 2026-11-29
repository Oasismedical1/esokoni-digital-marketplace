import Link from "next/link";

import { cn } from "@/lib/cn";

/**
 * Temporary ESOKONI logo drawn in code from the brand colours. Replace the <Mark /> drawing with
 * the designer's SVG when the final files arrive (public/logo/), keeping the same props.
 * The wordmark uses a plain "O" so the name reads correctly at small sizes.
 */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <path d="M24 18v-4a8 8 0 0 1 16 0v4" fill="none" stroke="#0A1250" strokeWidth="4" strokeLinecap="round" />
      <path d="M16 18h32l5 36H11z" fill="#0A1250" />
      <path d="M22 36c4-3 7-3 10 0l6-4c3-2 6-1 8 1" fill="none" stroke="#fff" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M5 44c2-12 22-20 46-17-17 0-35 7-40 19z" fill="#00A86B" />
      <path d="M9 52c12 3 36-3 50-19-9 16-28 25-50 19z" fill="#C9A24A" />
    </svg>
  );
}

type Props = { className?: string; tagline?: boolean; inverted?: boolean; href?: string | null };

export function Logo({ className, tagline = false, inverted = false, href = "/" }: Props) {
  const body = (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <Mark className="size-9 shrink-0" />
      <span className="leading-none">
        <span className={cn("block text-[22px] font-extrabold tracking-wide", inverted ? "text-white" : "text-navy-800")}>
          ESOK<span className="text-emerald-500">O</span>NI
        </span>
        {tagline && (
          <span className={cn("mt-1 block text-[11px] font-medium tracking-wider", inverted ? "text-navy-100" : "text-muted")}>
            Buy <span className="text-emerald-500">•</span> Sell <span className="text-gold-500">•</span> Connect
          </span>
        )}
      </span>
    </span>
  );
  return href ? (
    <Link href={href} aria-label="ESOKONI home" className="inline-flex">
      {body}
    </Link>
  ) : (
    body
  );
}
