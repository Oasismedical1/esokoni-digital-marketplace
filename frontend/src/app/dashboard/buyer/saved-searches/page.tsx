"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, Bookmark, ExternalLink, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { rows, type SavedSearch } from "@/components/dashboard/hooks";
import { ButtonLink, Card, EmptyState, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { CONDITION_LABELS, LISTING_TYPE_LABELS, POSTED_LABELS, SELLER_TYPE_LABELS } from "@/lib/labels";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { formatMoney, timeAgo } from "@/utils/format";

const pretty = (slug: string) => slug.replace(/[-_]+/g, " ").replace(/^\w/, (c) => c.toUpperCase());

/** "Toyota" · Vehicles · Soroti · UGX 5,000,000 to 20,000,000 ... */
function describe(p: Record<string, string>): string[] {
  const out: string[] = [];
  if (p.q) out.push(`"${p.q}"`);
  if (p.category) out.push(pretty(p.category));
  if (p.district) out.push(pretty(p.district));
  if (p.min_price || p.max_price) {
    out.push(p.min_price && p.max_price ? `${formatMoney(p.min_price)} to ${formatMoney(p.max_price)}` : p.min_price ? `From ${formatMoney(p.min_price)}` : `Up to ${formatMoney(p.max_price)}`);
  }
  if (p.listing_type) out.push(LISTING_TYPE_LABELS[p.listing_type] ?? p.listing_type);
  if (p.condition) out.push(CONDITION_LABELS[p.condition] ?? p.condition);
  if (p.seller_type) out.push(SELLER_TYPE_LABELS[p.seller_type] ?? p.seller_type);
  if (p.posted) out.push(POSTED_LABELS[p.posted] ?? p.posted);
  if (p.verified === "true") out.push("Verified sellers");
  if (p.featured === "true") out.push("Featured");
  for (const [k, v] of Object.entries(p)) {
    const m = k.match(/^attr_(.+?)(_min|_max)?$/);
    if (m) out.push(`${pretty(m[1])}${m[2] === "_min" ? " from " : m[2] === "_max" ? " up to " : ": "}${v}`);
  }
  return out;
}

function Row({ s, onChange, onDelete }: { s: SavedSearch; onChange: (patch: Partial<SavedSearch>) => Promise<void>; onDelete: () => void }) {
  const [name, setName] = useState(s.name);
  const [error, setError] = useState("");
  const href = `${routes.search()}?${new URLSearchParams(s.params)}`;
  const save = (patch: Partial<SavedSearch>) => onChange(patch).catch((e) => setError(e instanceof ApiError ? e.message : "Could not save."));
  const toggleChannel = (ch: "email" | "push") =>
    save({ channels: s.channels.includes(ch) ? s.channels.filter((c) => c !== ch) : [...s.channels, ch] });

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <label className="sr-only" htmlFor={`ss-${s.id}`}>Name of this search</label>
          <input
            suppressHydrationWarning
            id={`ss-${s.id}`}
            value={name}
            maxLength={120}
            onChange={(e) => setName(e.target.value)}
            onBlur={() => name.trim() && name !== s.name && void save({ name: name.trim() })}
            className="w-full rounded-control border border-transparent bg-transparent px-1 py-0.5 text-lg font-bold text-navy-800 hover:border-line focus:border-emerald-500 focus:outline-none"
          />
          <ul className="mt-1 flex flex-wrap gap-1.5">
            {describe(s.params).map((t) => (
              <li key={t} className="rounded-full bg-surface px-2.5 py-0.5 text-xs font-medium text-navy-800">{t}</li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">Saved {timeAgo(s.created_at)}</p>
        </div>
        <div className="flex gap-2">
          <Link href={href} className="inline-flex h-9 items-center gap-1.5 rounded-control bg-emerald-700 px-3 text-sm font-semibold text-white hover:bg-emerald-800">
            <ExternalLink className="size-4" aria-hidden="true" /> See results
          </Link>
          <button
            suppressHydrationWarning
            type="button"
            onClick={onDelete}
            aria-label={`Delete ${s.name}`}
            className="grid size-9 place-items-center rounded-control border border-line text-muted hover:border-danger hover:text-danger"
          >
            <Trash2 className="size-4" />
          </button>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 border-t border-line pt-4 text-sm">
        <button
          suppressHydrationWarning
          type="button"
          onClick={() => void save({ alerts_enabled: !s.alerts_enabled })}
          aria-pressed={s.alerts_enabled}
          className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 font-semibold ${s.alerts_enabled ? "bg-emerald-50 text-emerald-800" : "bg-surface text-muted"}`}
        >
          {s.alerts_enabled ? <Bell className="size-4" aria-hidden="true" /> : <BellOff className="size-4" aria-hidden="true" />}
          {s.alerts_enabled ? "Alerts on" : "Alerts off"}
        </button>
        {s.alerts_enabled && (
          <>
            <label className="flex items-center gap-2">
              <span className="text-muted">How often</span>
              <select suppressHydrationWarning value={s.frequency} onChange={(e) => void save({ frequency: e.target.value as SavedSearch["frequency"] })} className="h-9 rounded-control border border-line bg-white px-2 text-sm text-ink focus:border-emerald-500 focus:outline-none">
                <option value="instant">As soon as they appear</option>
                <option value="daily">Once a day</option>
                <option value="weekly">Once a week</option>
              </select>
            </label>
            <span className="flex items-center gap-3">
              <span className="text-muted">Also by</span>
              {(["email", "push"] as const).map((ch) => (
                <label key={ch} className="flex items-center gap-1.5">
                  <input suppressHydrationWarning type="checkbox" checked={s.channels.includes(ch)} onChange={() => void toggleChannel(ch)} className="size-4 accent-emerald-700" />
                  {ch === "email" ? "E-mail" : "Phone notification"}
                </label>
              ))}
            </span>
          </>
        )}
      </div>
      {error && <p className="mt-2 text-sm text-danger" role="alert">{error}</p>}
    </Card>
  );
}

export default function SavedSearchesPage() {
  const { user } = useSession();
  const qc = useQueryClient();
  const key = ["saved-searches", user?.id];
  const { data, isLoading } = useQuery({
    queryKey: key,
    enabled: Boolean(user),
    queryFn: () => api.get<Paginated<SavedSearch> | SavedSearch[]>("saved-searches/"),
  });
  const items = rows<SavedSearch>(data);

  async function update(id: number, patch: Partial<SavedSearch>) {
    const fresh = await api.patch<SavedSearch>(`saved-searches/${id}/`, patch);
    qc.setQueryData<Paginated<SavedSearch> | SavedSearch[]>(key, (old) => {
      if (!old) return old;
      const swap = (list: SavedSearch[]) => list.map((x) => (x.id === id ? fresh : x));
      return Array.isArray(old) ? swap(old) : { ...old, results: swap(old.results) };
    });
  }

  async function remove(s: SavedSearch) {
    if (!window.confirm(`Delete the saved search "${s.name}"? Its alerts stop too.`)) return;
    await api.delete(`saved-searches/${s.id}/`).catch(() => undefined);
    void qc.invalidateQueries({ queryKey: ["saved-searches"] });
    void qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
  }

  return (
    <>
      <PageTitle title="Saved searches" text="Get an alert when new adverts match. Save a search from any results page with the Save search button." />
      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No saved searches yet"
          text="Search for something, set the filters you want, then press Save search."
          action={<ButtonLink href={routes.search()} icon={<Bookmark className="size-4" />}>Start a search</ButtonLink>}
        />
      ) : (
        <div className="space-y-3">
          {items.map((s) => (
            <Row key={s.id} s={s} onChange={(p) => update(s.id, p)} onDelete={() => void remove(s)} />
          ))}
        </div>
      )}
    </>
  );
}
