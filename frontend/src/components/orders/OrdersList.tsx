"use client";

import { useQuery } from "@tanstack/react-query";
import { ShoppingBag } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { rows } from "@/components/dashboard/hooks";
import { Badge, Button, Card, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { formatMoney, timeAgo } from "@/utils/format";

import { ORDER_TONE, statusText } from "./status";
import type { Order } from "./types";

const TABS = [
  { key: "open", label: "Open" },
  { key: "closed", label: "Finished" },
  { key: "", label: "All" },
] as const;

/** Orders received (role seller) or placed (role buyer), newest first. */
export function OrdersList({ role, empty }: { role: "buyer" | "seller"; empty: React.ReactNode }) {
  const { user } = useSession();
  const [tab, setTab] = useState<string>("open");
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({
    queryKey: ["orders", role, user?.id, tab, page],
    enabled: Boolean(user),
    refetchInterval: 30_000,
    queryFn: () => api.get<Paginated<Order>>("orders/", { role, status: tab || undefined, page }),
  });
  const items = rows<Order>(data);
  const hasNext = Boolean(data && !Array.isArray(data) && data.next);

  return (
    <>
      <div className="mb-4 flex gap-1.5" role="tablist">
        {TABS.map((t) => (
          <button suppressHydrationWarning key={t.key} type="button" role="tab" aria-selected={tab === t.key}
            onClick={() => { setTab(t.key); setPage(1); }}
            className={cn("rounded-full px-3.5 py-1.5 text-sm font-semibold", tab === t.key ? "bg-navy-800 text-white" : "bg-white text-navy-800 ring-1 ring-line hover:bg-navy-50")}>
            {t.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-24" />)}</div>
      ) : items.length === 0 ? (
        <Card className="flex flex-col items-center gap-3 p-8 text-center">
          <ShoppingBag className="size-8 text-muted" aria-hidden="true" />
          {empty}
        </Card>
      ) : (
        <ul className="space-y-3">
          {items.map((o) => (
            <li key={o.reference}>
              <Link href={`/dashboard/orders/${o.reference}`} className="flex gap-3 rounded-card border border-line bg-white p-3 shadow-card transition hover:border-emerald-600">
                {o.listing?.photo ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={o.listing.photo} alt="" className="size-16 shrink-0 rounded-control object-cover" />
                ) : (
                  <span className="grid size-16 shrink-0 place-items-center rounded-control bg-surface">
                    <ShoppingBag className="size-6 text-muted" aria-hidden="true" />
                  </span>
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-muted">{o.reference} · {timeAgo(o.created_at)}</p>
                    <Badge tone={ORDER_TONE[o.status]}>{statusText(o.status, o.role, o.fulfilment)}</Badge>
                  </div>
                  <p className="mt-0.5 truncate font-bold text-navy-800">{o.quantity} x {o.title}</p>
                  <p className="text-sm text-muted">
                    {role === "seller" ? `From ${o.other_party.name}` : `Seller: ${o.other_party.name}`} · {o.fulfilment_display}
                    {o.total !== null && ` · ${formatMoney(o.total, o.currency)}`}
                  </p>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {(page > 1 || hasNext) && (
        <div className="mt-4 flex justify-between">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Newer</Button>
          <Button variant="outline" size="sm" disabled={!hasNext} onClick={() => setPage(page + 1)}>Older</Button>
        </div>
      )}
    </>
  );
}
