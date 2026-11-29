"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Bell, CheckCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Button, EmptyState, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { timeAgo } from "@/utils/format";

type Note = { id: number; kind: string; category: string; category_label: string; title: string; body: string; link: string; is_read: boolean; created_at: string };
type Page = Paginated<Note> & { unread?: number };

const FILTERS: [string, string][] = [
  ["", "All"], ["unread", "Unread"], ["messages", "Messages & enquiries"], ["adverts", "Adverts & alerts"],
  ["payments", "Payments"], ["business", "Business"], ["account_security", "Security"],
];

/** Django links look like /listings/ESK-1 or /settings/security: keep them inside the website. */
function localLink(link: string): string {
  if (!link) return "";
  try {
    const u = new URL(link, window.location.origin);
    if (u.origin !== window.location.origin) return "";
    if (u.pathname.startsWith("/settings/")) return "/settings?tab=" + (u.pathname.includes("security") ? "security" : "notifications");
    if (u.pathname === "/account") return "/settings";
    if (u.pathname.startsWith("/billing/subscription") || u.pathname === "/billing") return "/dashboard/billing";
    return u.pathname + u.search;
  } catch {
    return "";
  }
}

export default function NotificationsPage() {
  const { user } = useSession();
  const qc = useQueryClient();
  const router = useRouter();
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(1);
  const key = ["notifications", user?.id, filter, page];
  const { data, isLoading } = useQuery({
    queryKey: key,
    enabled: Boolean(user),
    queryFn: () =>
      api.get<Page>("communications/notifications/", { page, unread: filter === "unread" ? 1 : undefined, category: filter && filter !== "unread" ? filter : undefined }),
  });
  const items: Note[] = data?.results ?? [];
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["notifications"] });
    void qc.invalidateQueries({ queryKey: ["unread-notifications"] });
  };

  async function open(n: Note) {
    if (!n.is_read) {
      await api.post("communications/notifications/mark-read/", { ids: [n.id] }).catch(() => undefined);
      refresh();
    }
    const to = localLink(n.link);
    if (to) router.push(to);
  }

  return (
    <>
      <PageTitle
        title="Notifications"
        text={data?.unread ? `${data.unread} unread` : "You are up to date."}
        action={
          <Button
            variant="outline"
            size="sm"
            icon={<CheckCheck className="size-4" />}
            disabled={!data?.unread}
            onClick={async () => {
              await api.post("communications/notifications/mark-all-read/").catch(() => undefined);
              refresh();
            }}
          >
            Mark all as read
          </Button>
        }
      />
      <div className="-mx-4 mb-4 flex gap-1.5 overflow-x-auto px-4 sm:mx-0 sm:px-0">
        {FILTERS.map(([v, l]) => (
          <button
            suppressHydrationWarning
            key={v}
            type="button"
            onClick={() => {
              setFilter(v);
              setPage(1);
            }}
            className={cn("shrink-0 rounded-full border px-3 py-1.5 text-sm font-semibold", filter === v ? "border-navy-800 bg-navy-800 text-white" : "border-line bg-white text-navy-800 hover:bg-navy-50")}
          >
            {l}
          </button>
        ))}
      </div>
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !items.length ? (
        <EmptyState title="Nothing here" text="Messages, enquiries, advert updates and payment receipts appear here." />
      ) : (
        <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-white shadow-card">
          {items.map((n) => (
            <li key={n.id} className={cn("flex gap-3 p-4", !n.is_read && "bg-emerald-50/60")}>
              <span className={cn("mt-1 grid size-9 shrink-0 place-items-center rounded-full", n.is_read ? "bg-surface text-muted" : "bg-emerald-700 text-white")}>
                <Bell className="size-4" aria-hidden="true" />
              </span>
              <button suppressHydrationWarning type="button" onClick={() => void open(n)} className="min-w-0 flex-1 text-left">
                <span className={cn("block text-sm", n.is_read ? "font-semibold text-navy-800" : "font-extrabold text-navy-800")}>{n.title}</span>
                {n.body && <span className="mt-0.5 block text-sm text-ink">{n.body}</span>}
                <span className="mt-1 block text-xs text-muted">{n.category_label} · {timeAgo(n.created_at)}</span>
              </button>
              <button
                suppressHydrationWarning
                type="button"
                aria-label="Archive"
                title="Archive"
                onClick={async () => {
                  await api.post("communications/notifications/archive/", { ids: [n.id] }).catch(() => undefined);
                  refresh();
                }}
                className="grid size-8 shrink-0 place-items-center rounded-control text-muted hover:bg-navy-50 hover:text-navy-800"
              >
                <Archive className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {(data?.next || page > 1) && (
        <div className="mt-6 flex justify-center gap-2">
          <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
          <Button variant="outline" size="sm" disabled={!data?.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
        </div>
      )}
    </>
  );
}
