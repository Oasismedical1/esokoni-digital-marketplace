import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export function CountBadge({ n }: { n: number }) {
  if (!n) return null;
  return (
    <span className="absolute -right-1 -top-1 min-w-5 rounded-full bg-danger px-1 text-center text-[11px] font-bold leading-5 text-white">
      {n > 99 ? "99+" : n}
    </span>
  );
}

export function IconLink({ href, label, count = 0, children, className }: {
  href: string;
  label: string;
  count?: number;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link
      href={href}
      aria-label={count ? `${label} (${count} unread)` : label}
      title={label}
      className={cn("relative grid size-10 place-items-center rounded-control text-navy-800 hover:bg-navy-50", className)}
    >
      {children}
      <CountBadge n={count} />
    </Link>
  );
}
