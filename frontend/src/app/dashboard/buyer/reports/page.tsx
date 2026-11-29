"use client";

import { useQuery } from "@tanstack/react-query";
import { Flag } from "lucide-react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { rows } from "@/components/dashboard/hooks";
import { Badge, Card, EmptyState, Skeleton, type BadgeTone } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { timeAgo } from "@/utils/format";

type Report = {
  id: number;
  target_type: string;
  target: string;
  reason_display: string;
  details: string;
  status: string;
  status_display: string;
  outcome: string;
  outcome_display: string;
  outcome_note: string;
  created_at: string;
  resolved_at: string | null;
};

const TONE: Record<string, BadgeTone> = { open: "gold", investigating: "navy", resolved: "emerald", dismissed: "neutral" };

export default function MyReportsPage() {
  const { user } = useSession();
  const { data, isLoading } = useQuery({
    queryKey: ["my-reports", user?.id],
    enabled: Boolean(user),
    queryFn: () => api.get<Paginated<Report> | Report[]>("reports/mine/"),
  });
  const items = rows<Report>(data);

  return (
    <>
      <PageTitle title="My reports" text="Adverts and accounts you reported, and what our team decided. Reports are confidential." />
      {isLoading ? (
        <Skeleton className="h-24" />
      ) : items.length === 0 ? (
        <EmptyState title="No reports" text="If an advert looks wrong, use Report this advert on its page. Our team reviews every report." />
      ) : (
        <ul className="space-y-3">
          {items.map((r) => (
            <li key={r.id}>
              <Card className="p-4 sm:p-5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 font-bold text-navy-800">
                      <Flag className="size-4 text-danger" aria-hidden="true" />
                      {r.reason_display}
                    </p>
                    <p className="text-sm text-muted">{r.target}</p>
                  </div>
                  <Badge tone={TONE[r.status] ?? "neutral"}>{r.status_display}</Badge>
                </div>
                {r.details && <p className="mt-2 text-sm text-ink">{r.details}</p>}
                {(r.outcome_display || r.outcome_note) && r.resolved_at && (
                  <p className="mt-3 rounded-control bg-surface p-3 text-sm">
                    <span className="font-semibold text-navy-800">Outcome: </span>
                    {r.outcome_display}
                    {r.outcome_note && ` - ${r.outcome_note}`}
                  </p>
                )}
                <p className="mt-2 text-xs text-muted">
                  Reported {timeAgo(r.created_at)}
                  {r.resolved_at && ` · closed ${timeAgo(r.resolved_at)}`}
                </p>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
