"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { Input, Skeleton } from "@/components/ui";
import { listingsService } from "@/services/listings";
import type { CategoryNode } from "@/types/api";

type Pick = { node: CategoryNode; path: CategoryNode[] };

function flatten(nodes: CategoryNode[], path: CategoryNode[] = []): Pick[] {
  return nodes.flatMap((n) => [{ node: n, path: [...path, n] }, ...flatten(n.children, [...path, n])]);
}

/** Step 1: choose the most specific category, by tapping through or by typing. */
export function CategoryPicker({ onPick }: { onPick: (slug: string) => void }) {
  const { data, isLoading } = useQuery({ queryKey: ["category-tree"], queryFn: listingsService.categories, staleTime: 10 * 60 * 1000 });
  const [trail, setTrail] = useState<CategoryNode[]>([]);
  const [q, setQ] = useState("");
  const all = useMemo(() => flatten(data ?? []), [data]);
  const matches = q.trim().length >= 2 ? all.filter((p) => p.node.name.toLowerCase().includes(q.trim().toLowerCase()) && !p.node.children.length).slice(0, 12) : [];
  const level = trail.length ? trail[trail.length - 1].children : data ?? [];

  if (isLoading) return <Skeleton className="h-64" />;

  return (
    <div className="space-y-4">
      <div className="relative">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden="true" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type what you are selling, e.g. phone, land, cows" className="pl-10" aria-label="Find a category" />
      </div>

      {matches.length > 0 ? (
        <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-white">
          {matches.map(({ node, path }) => (
            <li key={node.id}>
              <button suppressHydrationWarning type="button" onClick={() => onPick(node.slug)} className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left hover:bg-navy-50">
                <span>
                  <span className="block font-semibold text-navy-800">{node.name}</span>
                  <span className="block text-xs text-muted">{path.slice(0, -1).map((p) => p.name).join(" › ")}</span>
                </span>
                <ChevronRight className="size-4 text-muted" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <>
          {trail.length > 0 && (
            <button suppressHydrationWarning type="button" onClick={() => setTrail((t) => t.slice(0, -1))} className="inline-flex items-center gap-1 text-sm font-semibold text-navy-800 hover:underline">
              <ChevronLeft className="size-4" aria-hidden="true" />
              {trail.map((t) => t.name).join(" › ")}
            </button>
          )}
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {level.map((n) => (
              <button
                suppressHydrationWarning
                key={n.id}
                type="button"
                onClick={() => (n.children.length ? setTrail((t) => [...t, n]) : onPick(n.slug))}
                className="flex items-center justify-between gap-2 rounded-card border border-line bg-white px-4 py-3.5 text-left font-semibold text-navy-800 transition hover:border-emerald-600 hover:bg-emerald-50"
              >
                {n.name}
                {n.children.length > 0 && <ChevronRight className="size-4 shrink-0 text-muted" aria-hidden="true" />}
              </button>
            ))}
          </div>
          {trail.length > 0 && (
            <button suppressHydrationWarning type="button" onClick={() => onPick(trail[trail.length - 1].slug)} className="text-sm font-semibold text-emerald-700 hover:underline">
              None of these fit - post in {trail[trail.length - 1].name}
            </button>
          )}
        </>
      )}
    </div>
  );
}
