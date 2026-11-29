import { BadgeCheck, MapPin } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { routes } from "@/lib/routes";
import type { HomeBusiness } from "@/types/api";

export function BusinessStrip({ businesses }: { businesses: HomeBusiness[] }) {
  return (
    <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-2 sm:mx-0 sm:grid sm:grid-cols-2 sm:overflow-visible sm:px-0 lg:grid-cols-4">
      {businesses.map((b) => (
        <Link
          key={b.id}
          href={routes.business(b.slug)}
          className="flex w-64 shrink-0 snap-start items-center gap-3 rounded-card border border-line bg-white p-4 shadow-card hover:border-emerald-200 sm:w-auto"
        >
          <span className="relative grid size-14 shrink-0 place-items-center overflow-hidden rounded-control bg-navy-50 text-lg font-bold text-navy-700">
            {b.logo ? <Image src={b.logo} alt="" fill sizes="56px" className="object-cover" /> : b.name.charAt(0)}
          </span>
          <span className="min-w-0">
            <span className="flex items-center gap-1 font-semibold text-navy-800">
              <span className="truncate">{b.name}</span>
              <BadgeCheck className="size-4 shrink-0 text-emerald-600" aria-label="Verified business" />
            </span>
            <span className="block truncate text-xs text-muted">{b.business_type}</span>
            {b.district && (
              <span className="mt-0.5 flex items-center gap-1 text-xs text-muted">
                <MapPin className="size-3" aria-hidden="true" />
                {b.district}
              </span>
            )}
            {b.spotlight && <span className="mt-1 inline-block rounded-full bg-gold-500 px-2 text-[11px] font-semibold text-navy-900">Spotlight</span>}
          </span>
        </Link>
      ))}
    </div>
  );
}
