"use client";

import { Bookmark, SlidersHorizontal, X } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { useFilterNav } from "@/hooks/useFilterNav";
import { useSession } from "@/hooks/useSession";
import { CONDITION_LABELS, LISTING_TYPE_LABELS, ORDERING_LABELS, POSTED_LABELS, SELLER_TYPE_LABELS } from "@/lib/labels";
import { routes } from "@/lib/routes";
import { activeFilterKeys } from "@/lib/search-params";
import { api } from "@/services/api";
import type { DetailFilter } from "@/types/api";
import { CURRENCY } from "@/lib/config";

import { FiltersPanel } from "./FiltersPanel";

const KNOWN: Record<string, Record<string, string>> = {
  condition: CONDITION_LABELS,
  listing_type: LISTING_TYPE_LABELS,
  posted: POSTED_LABELS,
  seller_type: SELLER_TYPE_LABELS,
};
const NAMES: Record<string, string> = {
  district: "District", min_price: `From ${CURRENCY}`, max_price: `Up to ${CURRENCY}`, verified: "Verified", featured: "Featured",
  town: "Town", locality: "Area", price_type: "Price", negotiable: "Negotiable", business: "Business",
};

function chipLabel(key: string, value: string, details: DetailFilter[]) {
  if (KNOWN[key]) return KNOWN[key][value] ?? value;
  if (key === "verified") return "Verified sellers";
  if (key === "featured") return "Featured";
  if (key === "min_price" || key === "max_price") return `${NAMES[key]} ${Number(value).toLocaleString("en-UG")}`;
  const m = key.match(/^attr_(.+?)(_min|_max)?$/);
  if (m) {
    const f = details.find((d) => d.key === m[1]);
    const label = f?.label ?? m[1];
    if (m[2] === "_min") return `${label} from ${value}`;
    if (m[2] === "_max") return `${label} up to ${value}`;
    return `${label}: ${value === "true" ? "Yes" : value === "false" ? "No" : value}`;
  }
  return `${NAMES[key] ?? key}: ${value}`;
}

/** Count, sort order, active filter chips, phone filter button and "Save search". */
export function ResultsBar({ count, details = [], orderings, searchName }: {
  count: number;
  details?: DetailFilter[];
  orderings: string[];
  searchName: string;
}) {
  const { params, apply, pending } = useFilterNav();
  const [open, setOpen] = useState(false);
  const current = Object.fromEntries(params.entries());
  const chips = activeFilterKeys(current);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted" aria-live="polite">
          {pending ? "Updating..." : `${count.toLocaleString("en-UG")} advert${count === 1 ? "" : "s"}`}
        </p>
        <div className="flex items-center gap-2">
          <SaveSearch name={searchName} params={current} />
          <button suppressHydrationWarning
            type="button"
            onClick={() => setOpen(true)}
            className="inline-flex h-10 items-center gap-1.5 rounded-control border border-line bg-white px-3 text-sm font-semibold lg:hidden"
          >
            <SlidersHorizontal className="size-4" aria-hidden="true" />
            Filters{chips.length ? ` (${chips.length})` : ""}
          </button>
          <label className="sr-only" htmlFor="ordering">Sort by</label>
          <select suppressHydrationWarning
            id="ordering"
            value={params.get("ordering") ?? (params.get("q") ? "relevant" : "newest")}
            onChange={(e) => apply({ ordering: e.target.value })}
            className="h-10 rounded-control border border-line bg-white px-3 text-sm font-medium focus:border-emerald-500 focus:outline-none"
          >
            {orderings.map((o) => (
              <option key={o} value={o}>
                {ORDERING_LABELS[o] ?? o}
              </option>
            ))}
          </select>
        </div>
      </div>
      {chips.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {chips.map((k) => (
            <button suppressHydrationWarning
              key={k}
              type="button"
              onClick={() => apply({ [k]: null })}
              className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-200 hover:bg-emerald-100"
            >
              {chipLabel(k, current[k], details)}
              <X className="size-3.5" aria-label="Remove" />
            </button>
          ))}
        </div>
      )}
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Filters">
          <button suppressHydrationWarning type="button" aria-label="Close filters" className="absolute inset-0 bg-navy-950/50" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 right-0 flex w-[88%] max-w-sm flex-col bg-white shadow-lift">
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <p className="font-bold">Filters</p>
              <button suppressHydrationWarning type="button" onClick={() => setOpen(false)} aria-label="Close" className="grid size-9 place-items-center rounded-control hover:bg-navy-50">
                <X className="size-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-4">
              <FiltersPanel details={details} />
            </div>
            <div className="border-t border-line p-3">
              <button suppressHydrationWarning type="button" onClick={() => setOpen(false)} className="h-11 w-full rounded-control bg-emerald-700 font-semibold text-white">
                Show {count.toLocaleString("en-UG")} advert{count === 1 ? "" : "s"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function SaveSearch({ name, params }: { name: string; params: Record<string, string> }) {
  const { user } = useSession();
  const router = useRouter();
  const path = usePathname();
  const [state, setState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  async function save() {
    if (!user) {
      router.push(routes.login(`${path}?${new URLSearchParams(params)}`));
      return;
    }
    setState("saving");
    const { page: _page, ordering: _ordering, ...filters } = params;
    try {
      await api.post("saved-searches/", { name: name.slice(0, 120), params: filters });
      setState("saved");
    } catch {
      setState("error");
    }
  }
  return (
    <button suppressHydrationWarning
      type="button"
      onClick={save}
      disabled={state === "saving" || state === "saved"}
      className="inline-flex h-10 items-center gap-1.5 rounded-control border border-line bg-white px-3 text-sm font-semibold text-navy-800 hover:bg-navy-50 disabled:opacity-70"
      title="Get alerts when new adverts match"
    >
      <Bookmark className="size-4" aria-hidden="true" fill={state === "saved" ? "currentColor" : "none"} />
      <span className="hidden sm:inline">{state === "saved" ? "Search saved" : state === "error" ? "Try again" : "Save search"}</span>
    </button>
  );
}
