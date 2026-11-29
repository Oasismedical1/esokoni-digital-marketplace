"use client";

import { useState } from "react";

import { useDistricts } from "@/hooks/useDistricts";
import { useFilterNav } from "@/hooks/useFilterNav";
import { cn } from "@/lib/cn";
import { CONDITION_LABELS, LISTING_TYPE_LABELS, POSTED_LABELS, SELLER_TYPE_LABELS } from "@/lib/labels";
import type { DetailFilter } from "@/types/api";
import { CURRENCY } from "@/lib/config";

const box = "rounded-control border border-line bg-white px-3 text-sm focus:border-emerald-500 focus:outline-none";

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <fieldset className="border-b border-line py-4 last:border-0">
      <legend className="mb-2 text-sm font-semibold text-navy-800">{title}</legend>
      {children}
    </fieldset>
  );
}

function Choice({ name, value, options, onChange }: {
  name: string;
  value: string;
  options: { value: string; label: string; count?: number }[];
  onChange: (v: string | null) => void;
}) {
  return (
    <div className="space-y-1">
      {options.map((o) => (
        <label key={o.value} className="flex cursor-pointer items-center gap-2 rounded-md px-1 py-1 text-sm hover:bg-navy-50">
          <input suppressHydrationWarning
            type="radio"
            name={name}
            checked={value === o.value}
            onChange={() => onChange(o.value)}
            onClick={() => value === o.value && onChange(null)}
            className="size-4 accent-emerald-700"
          />
          <span className="flex-1">{o.label}</span>
          {typeof o.count === "number" && <span className="text-xs text-muted">{o.count}</span>}
        </label>
      ))}
    </div>
  );
}

function Range({ minKey, maxKey, unit, placeholder = ["Min", "Max"] }: {
  minKey: string;
  maxKey: string;
  unit?: string;
  placeholder?: [string, string];
}) {
  const { params, apply } = useFilterNav();
  const [min, setMin] = useState(params.get(minKey) ?? "");
  const [max, setMax] = useState(params.get(maxKey) ?? "");
  return (
    <form
      className="flex items-center gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        apply({ [minKey]: min.replace(/[^\d.]/g, "") || null, [maxKey]: max.replace(/[^\d.]/g, "") || null });
      }}
    >
      <input suppressHydrationWarning value={min} onChange={(e) => setMin(e.target.value)} inputMode="decimal" placeholder={placeholder[0]} aria-label={`${placeholder[0]}${unit ? ` (${unit})` : ""}`} className={cn(box, "h-10 w-full")} />
      <span className="text-muted">-</span>
      <input suppressHydrationWarning value={max} onChange={(e) => setMax(e.target.value)} inputMode="decimal" placeholder={placeholder[1]} aria-label={`${placeholder[1]}${unit ? ` (${unit})` : ""}`} className={cn(box, "h-10 w-full")} />
      <button suppressHydrationWarning type="submit" className="h-10 shrink-0 rounded-control bg-navy-800 px-3 text-sm font-semibold text-white hover:bg-navy-700">
        Go
      </button>
    </form>
  );
}

function DistrictFilter({ param = "district" }: { param?: string }) {
  const { params, apply } = useFilterNav();
  const { data: districts = [] } = useDistricts();
  return (
    <select suppressHydrationWarning value={params.get(param) ?? ""} onChange={(e) => apply({ [param]: e.target.value || null })} className={cn(box, "h-10 w-full")} aria-label="District">
      <option value="">All Uganda</option>
      {districts.map((d) => (
        <option key={d.id} value={d.slug}>
          {d.name}
        </option>
      ))}
    </select>
  );
}

function Detail({ f }: { f: DetailFilter }) {
  const { params, apply } = useFilterNav();
  if (f.params)
    return (
      <Range
        key={`${params.get(f.params[0])}|${params.get(f.params[1])}`}
        minKey={f.params[0]}
        maxKey={f.params[1]}
        unit={f.unit}
        placeholder={f.unit ? [`Min ${f.unit}`, `Max ${f.unit}`] : ["Min", "Max"]}
      />
    );
  if (!f.param) return null;
  const param = f.param;
  const value = params.get(param) ?? "";
  if (f.type === "location") return <DistrictFilter param={param} />;
  if (f.type === "boolean")
    return <Choice name={param} value={value} options={[{ value: "true", label: "Yes" }, { value: "false", label: "No" }]} onChange={(v) => apply({ [param]: v })} />;
  if (f.options && f.options.length) {
    const opts = f.options.map((o) => ({ value: o.value, label: o.value, count: o.count }));
    if (opts.length > 8)
      return (
        <select suppressHydrationWarning value={value} onChange={(e) => apply({ [param]: e.target.value || null })} className={cn(box, "h-10 w-full")} aria-label={f.label}>
          <option value="">Any</option>
          {opts.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
              {typeof o.count === "number" ? ` (${o.count})` : ""}
            </option>
          ))}
        </select>
      );
    return <Choice name={param} value={value} options={opts} onChange={(v) => apply({ [param]: v })} />;
  }
  return <TextFilter key={value} param={param} label={f.label} />;
}

function TextFilter({ param, label }: { param: string; label: string }) {
  const { params, apply } = useFilterNav();
  const [v, setV] = useState(params.get(param) ?? "");
  return (
    <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); apply({ [param]: v.trim() || null }); }}>
      <input suppressHydrationWarning value={v} onChange={(e) => setV(e.target.value)} placeholder={label} aria-label={label} className={cn(box, "h-10 w-full")} />
      <button suppressHydrationWarning type="submit" className="h-10 rounded-control bg-navy-800 px-3 text-sm font-semibold text-white">Go</button>
    </form>
  );
}

function asOptions(map: Record<string, string>) {
  return Object.entries(map).map(([value, label]) => ({ value, label }));
}

/** Filters for search and category pages. Category details (make, year, size ...) come from Django. */
export function FiltersPanel({ details = [], className }: { details?: DetailFilter[]; className?: string }) {
  const { params, apply, clear } = useFilterNav();
  const set = (k: string) => (v: string | null) => apply({ [k]: v });
  return (
    <div className={className}>
      <div className="flex items-center justify-between pb-2">
        <p className="text-base font-bold text-navy-800">Filters</p>
        <button suppressHydrationWarning type="button" onClick={() => clear(["q", "ordering"])} className="text-sm font-semibold text-emerald-700 hover:underline">
          Clear all
        </button>
      </div>
      <Group title="Location">
        <DistrictFilter />
      </Group>
      <Group title={`Price (${CURRENCY})`}>
        <Range key={`${params.get("min_price")}|${params.get("max_price")}`} minKey="min_price" maxKey="max_price" />
      </Group>
      {details.map((f) => (
        <Group key={f.key} title={f.unit && !f.params ? `${f.label} (${f.unit})` : f.label}>
          <Detail f={f} />
        </Group>
      ))}
      <Group title="Condition">
        <Choice name="condition" value={params.get("condition") ?? ""} options={asOptions(CONDITION_LABELS)} onChange={set("condition")} />
      </Group>
      <Group title="Advert type">
        <Choice name="listing_type" value={params.get("listing_type") ?? ""} options={asOptions(LISTING_TYPE_LABELS)} onChange={set("listing_type")} />
      </Group>
      <Group title="Seller">
        <Choice name="seller_type" value={params.get("seller_type") ?? ""} options={asOptions(SELLER_TYPE_LABELS)} onChange={set("seller_type")} />
        <label className="mt-2 flex cursor-pointer items-center gap-2 px-1 text-sm">
          <input suppressHydrationWarning type="checkbox" checked={params.get("verified") === "true"} onChange={(e) => apply({ verified: e.target.checked ? "true" : null })} className="size-4 accent-emerald-700" />
          Verified sellers only
        </label>
      </Group>
      <Group title="Posted">
        <Choice name="posted" value={params.get("posted") ?? ""} options={asOptions(POSTED_LABELS)} onChange={set("posted")} />
      </Group>
      <Group title="Promotion">
        <label className="flex cursor-pointer items-center gap-2 px-1 text-sm">
          <input suppressHydrationWarning type="checkbox" checked={params.get("featured") === "true"} onChange={(e) => apply({ featured: e.target.checked ? "true" : null })} className="size-4 accent-emerald-700" />
          Featured adverts only
        </label>
      </Group>
    </div>
  );
}
