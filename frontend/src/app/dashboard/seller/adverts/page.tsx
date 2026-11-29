"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, Inbox, PlusCircle } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { rows } from "@/components/dashboard/hooks";
import { STATUS_TONE, type OwnerListing } from "@/components/seller/types";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { formatMoney, timeAgo } from "@/utils/format";

const TABS: [string, string][] = [
  ["", "All"], ["published", "Live"], ["pending", "In review"], ["draft", "Drafts"], ["rejected", "Needs changes"],
  ["expiring", "Ending soon"], ["expired", "Expired"], ["sold", "Sold"], ["archived", "Archived"],
];

type Action = { key: string; label: string; confirm?: string; danger?: boolean };

function actionsFor(l: OwnerListing): Action[] {
  const a: Action[] = [];
  if (["draft", "rejected"].includes(l.status)) a.push({ key: "submit", label: l.status === "rejected" ? "Send for review again" : "Publish" });
  if (["published", "expired"].includes(l.status)) a.push({ key: "renew", label: "Renew" }, { key: "mark-sold", label: "Mark as sold", confirm: "Mark this advert as sold? It stops showing to buyers." });
  if (l.status === "published") a.push({ key: "unpublish", label: "Take down", confirm: "Take this advert down? It goes back to your drafts." });
  if (!["pending", "suspended", "archived"].includes(l.status)) a.push({ key: "archive", label: "Archive", confirm: "Archive this advert? You keep it in your records but it cannot be edited." });
  if (["draft", "rejected"].includes(l.status)) a.push({ key: "delete", label: "Delete", confirm: "Delete this draft for good?", danger: true });
  return a;
}

function Row({ l, onDone }: { l: OwnerListing; onDone: () => void }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const cover = l.photos.find((p) => p.is_primary) ?? l.photos[0];
  const editable = !["suspended", "sold", "archived"].includes(l.status);

  async function run(a: Action) {
    if (a.confirm && !window.confirm(a.confirm)) return;
    setBusy(a.key);
    setError("");
    try {
      if (a.key === "delete") await api.delete(`my/listings/${l.public_reference}/`);
      else await api.post(`my/listings/${l.public_reference}/${a.key}/`);
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That did not work. Please try again.");
    } finally {
      setBusy("");
    }
  }

  return (
    <Card className="p-4">
      <div className="flex gap-4">
        <div className="size-20 shrink-0 overflow-hidden rounded-control bg-surface sm:size-24">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {cover ? <img src={cover.thumbnail || cover.image} alt="" className="size-full object-cover" /> : <span className="grid size-full place-items-center text-xs text-muted">No photo</span>}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <p className="font-bold text-navy-800">{l.title}</p>
            <Badge tone={STATUS_TONE[l.status]}>{l.status_display}</Badge>
          </div>
          <p className="font-semibold text-emerald-700">{l.price ? formatMoney(l.price, l.currency) : l.price_label}</p>
          <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
            <span>{l.public_reference}</span>
            <span className="inline-flex items-center gap-1"><Eye className="size-3.5" aria-hidden="true" /> {l.views_count}</span>
            <span className="inline-flex items-center gap-1"><Inbox className="size-3.5" aria-hidden="true" /> {l.inquiries_count}</span>
            <span>Updated {timeAgo(l.updated_at)}</span>
            {l.status === "published" && l.expires_at && <span>Ends {new Date(l.expires_at).toLocaleDateString("en-UG", { day: "numeric", month: "short" })}</span>}
          </p>
        </div>
      </div>
      {l.status === "rejected" && l.review_notes && <Alert tone="warning" className="mt-3" title="What to change">{l.review_notes}</Alert>}
      {l.status === "suspended" && <Alert tone="danger" className="mt-3" title="Suspended by ESOKONI">{l.review_notes || "Contact support or appeal from your notifications."}</Alert>}
      <div className="mt-3 flex flex-wrap gap-2 border-t border-line pt-3">
        {editable && <ButtonLink href={`/dashboard/seller/adverts/${l.public_reference}/edit`} size="sm" variant="outline">Edit</ButtonLink>}
        {["published", "expired", "sold"].includes(l.status) && <ButtonLink href={`/dashboard/seller/adverts/${l.public_reference}/results`} size="sm" variant="outline">Results</ButtonLink>}
        {l.status === "published" && <ButtonLink href={routes.listing(l.public_reference, l.title)} size="sm" variant="ghost">View</ButtonLink>}
        {l.status === "published" && <ButtonLink href={`/billing/promote?listing=${l.public_reference}`} size="sm" variant="gold">Promote</ButtonLink>}
        {actionsFor(l).map((a) => (
          <Button key={a.key} type="button" size="sm" variant={a.danger ? "danger" : a.key === "submit" ? "primary" : "ghost"} loading={busy === a.key} disabled={!!busy} onClick={() => void run(a)}>
            {a.label}
          </Button>
        ))}
      </div>
      {error && <p className="mt-2 text-sm text-danger" role="alert">{error}</p>}
    </Card>
  );
}

function Adverts() {
  const { user } = useSession();
  const qc = useQueryClient();
  const router = useRouter();
  const params = useSearchParams();
  const status = params.get("status") ?? "";
  const [page, setPage] = useState(1);
  const { data, isLoading } = useQuery({
    queryKey: ["my-listings", "list", user?.id, status, page],
    enabled: Boolean(user),
    queryFn: () => api.get<Paginated<OwnerListing>>("my/listings/", { status: status || undefined, page }),
  });
  const items = rows<OwnerListing>(data);
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["my-listings"] });
    void qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  return (
    <>
      <PageTitle title="My adverts" action={<ButtonLink href="/post-advertisement" icon={<PlusCircle className="size-4" />}>Post an advert</ButtonLink>} />
      <div className="-mx-4 mb-4 flex gap-1.5 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0">
        {TABS.map(([v, l]) => (
          <button
            suppressHydrationWarning
            key={v}
            type="button"
            onClick={() => {
              setPage(1);
              router.replace(v ? `/dashboard/seller/adverts?status=${v}` : "/dashboard/seller/adverts", { scroll: false });
            }}
            className={cn("shrink-0 rounded-full border px-3 py-1.5 text-sm font-semibold", status === v ? "border-navy-800 bg-navy-800 text-white" : "border-line bg-white text-navy-800 hover:bg-navy-50")}
          >
            {l}
          </button>
        ))}
      </div>
      {isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState title={status ? "Nothing here" : "No adverts yet"} text={status ? "No adverts with this status." : "Post your first advert - it is free."} action={<ButtonLink href="/post-advertisement">Post an advert</ButtonLink>} />
      ) : (
        <div className="space-y-3">
          {items.map((l) => (
            <Row key={l.public_reference} l={l} onDone={refresh} />
          ))}
          {(data?.next || page > 1) && (
            <div className="flex justify-center gap-2 pt-3">
              <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <Button variant="outline" size="sm" disabled={!data?.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          )}
        </div>
      )}
    </>
  );
}

export default function MyAdvertsPage() {
  return (
    <Suspense fallback={<Skeleton className="h-64" />}>
      <Adverts />
    </Suspense>
  );
}
