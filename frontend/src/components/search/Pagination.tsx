import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/cn";

/** Numbered pages as normal links (search engines can follow them). */
export function Pagination({ basePath, params, page, count, pageSize = 20 }: {
  basePath: string;
  params: Record<string, string>;
  page: number;
  count: number;
  pageSize?: number;
}) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  const href = (p: number) => {
    const q = new URLSearchParams(params);
    if (p > 1) q.set("page", String(p));
    else q.delete("page");
    const s = q.toString();
    return `${basePath}${s ? `?${s}` : ""}`;
  };
  const nums = Array.from(new Set([1, page - 1, page, page + 1, pages])).filter((n) => n >= 1 && n <= pages).sort((a, b) => a - b);
  const cell = "grid h-10 min-w-10 place-items-center rounded-control px-3 text-sm font-semibold";
  return (
    <nav aria-label="Pages" className="mt-8 flex items-center justify-center gap-1">
      {page > 1 && (
        <Link href={href(page - 1)} rel="prev" className={cn(cell, "border border-line bg-white hover:bg-navy-50")} aria-label="Previous page">
          <ChevronLeft className="size-4" />
        </Link>
      )}
      {nums.map((n, i) => (
        <span key={n} className="flex items-center gap-1">
          {i > 0 && n - nums[i - 1] > 1 && <span className="px-1 text-muted">…</span>}
          <Link
            href={href(n)}
            aria-current={n === page ? "page" : undefined}
            className={cn(cell, n === page ? "bg-navy-800 text-white" : "border border-line bg-white hover:bg-navy-50")}
          >
            {n}
          </Link>
        </span>
      ))}
      {page < pages && (
        <Link href={href(page + 1)} rel="next" className={cn(cell, "border border-line bg-white hover:bg-navy-50")} aria-label="Next page">
          <ChevronRight className="size-4" />
        </Link>
      )}
    </nav>
  );
}
