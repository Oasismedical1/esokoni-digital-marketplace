import Link from "next/link";

import { CategoryIcon } from "@/components/icons/CategoryIcon";
import { routes } from "@/lib/routes";
import type { CategoryNode } from "@/types/api";

const TINTS = ["bg-emerald-50 text-emerald-700", "bg-navy-50 text-navy-700", "bg-gold-50 text-gold-700"];

export function CategoryGrid({ categories }: { categories: CategoryNode[] }) {
  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-4 sm:gap-3 lg:grid-cols-5">
      {categories.map((c, i) => (
        <Link
          key={c.id}
          href={routes.category(c.slug)}
          className="group flex flex-col items-center gap-2 rounded-card border border-line bg-white p-3 text-center shadow-card transition hover:-translate-y-0.5 hover:border-emerald-200 sm:p-4"
        >
          <span className={`grid size-12 place-items-center rounded-full ${TINTS[i % TINTS.length]} transition group-hover:scale-105 sm:size-14`}>
            <CategoryIcon name={c.icon} className="size-6 sm:size-7" />
          </span>
          <span className="line-clamp-2 text-xs font-semibold text-navy-800 sm:text-sm">{c.name}</span>
          <span className="text-[11px] text-muted">{c.count.toLocaleString("en-UG")} ads</span>
        </Link>
      ))}
    </div>
  );
}
