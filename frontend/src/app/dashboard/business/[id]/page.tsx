"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, ExternalLink, Inbox, Megaphone, PlusCircle, Sparkles, Users } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { BusinessForm } from "@/components/business/BusinessForm";
import { BusinessTeam } from "@/components/business/BusinessTeam";
import { BusinessVerification } from "@/components/business/BusinessVerification";
import { BUSINESS_STATUS, type Business } from "@/components/business/types";
import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Alert, Badge, ButtonLink, Card, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";
import { timeAgo } from "@/utils/format";

type Numbers = { live_listings: number; total_views: number; inquiries: number; unanswered_inquiries: number; staff: number; listings_by_status: Record<string, number> };
type Activity = { id: number; action: string; detail: string; listing_reference: string | null; actor_name: string; created_at: string };

function Overview({ b }: { b: Business }) {
  const { data } = useQuery({ queryKey: ["business-dashboard", b.id], queryFn: () => api.get<Numbers>(`businesses/${b.id}/dashboard/`) });
  const tiles = [
    { label: "Live adverts", value: data?.live_listings, icon: Megaphone },
    { label: "Views", value: data?.total_views, icon: Eye },
    { label: "Enquiries", value: data?.inquiries, icon: Inbox, note: data?.unanswered_inquiries ? `${data.unanswered_inquiries} waiting` : "" },
    { label: "Team", value: data?.staff, icon: Users },
  ];
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map(({ label, value, icon: Icon, note }) => (
          <div key={label} className="rounded-card border border-line bg-white p-4 shadow-card">
            <Icon className="size-5 text-emerald-700" aria-hidden="true" />
            <div className="mt-3 text-2xl font-extrabold text-navy-800">{value === undefined ? <Skeleton className="h-7 w-10" /> : value.toLocaleString("en-UG")}</div>
            <p className="text-sm text-muted">{label}</p>
            {note && <p className="text-xs font-semibold text-gold-700">{note}</p>}
          </div>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <ButtonLink href="/post-advertisement" icon={<PlusCircle className="size-4" />}>Post an advert for {b.name}</ButtonLink>
        <ButtonLink href={`/dashboard/seller/adverts`} variant="outline">Manage adverts</ButtonLink>
        <ButtonLink href={`/dashboard/seller/enquiries`} variant="outline">Enquiries</ButtonLink>
        <ButtonLink href={`/pricing?for=business&business=${b.id}`} variant="outline">Business packages</ButtonLink>
        {b.verified && <ButtonLink href={`/billing/promote?business=${b.id}`} variant="gold" icon={<Sparkles className="size-4" />}>Promote this business</ButtonLink>}
      </div>
      <p className="text-sm text-muted">Tip: on the posting form, choose &quot;Post as {b.name}&quot; so the advert shows on your storefront.</p>
    </div>
  );
}

function ActivityLog({ id }: { id: number }) {
  const { data, error } = useQuery({ queryKey: ["business-activity", id], queryFn: () => api.get<Paginated<Activity>>(`businesses/${id}/activity/`) });
  if (error) return <Alert>Only the owner, admins and managers can see the activity log.</Alert>;
  return (
    <Card className="divide-y divide-line">
      {(data?.results ?? []).map((a) => (
        <div key={a.id} className="p-4 text-sm">
          <p>
            <span className="font-semibold text-navy-800">{a.actor_name || "Someone"}</span> <span className="text-ink">{a.action.replace(/_/g, " ")}</span>
            {a.listing_reference && <span className="text-muted"> · {a.listing_reference}</span>}
          </p>
          {a.detail && <p className="text-muted">{a.detail}</p>}
          <p className="text-xs text-muted">{timeAgo(a.created_at)}</p>
        </div>
      ))}
      {data && !data.results.length && <p className="p-4 text-sm text-muted">Nothing yet.</p>}
    </Card>
  );
}

function BusinessDashboard() {
  const { id } = useParams<{ id: string }>();
  const { user } = useSession();
  const params = useSearchParams();
  const router = useRouter();
  const qc = useQueryClient();
  const mine = useQuery({ queryKey: ["my-businesses", user?.id], enabled: Boolean(user), queryFn: () => api.get<Business[]>("businesses/my/") });
  const b: Business | undefined = (mine.data as Business[] | undefined)?.find((x) => String(x.id) === id);
  const role = b?.my_role ?? "viewer";
  const canManage = ["owner", "admin"].includes(role);
  const canEdit = canManage || role === "manager";
  const tabs = [
    ["overview", "Overview"],
    ...(canEdit ? [["profile", "Storefront details"]] : []),
    ["team", "Team"],
    ...(canManage ? [["verification", "Verification"]] : []),
    ...(canEdit ? [["activity", "Activity"]] : []),
  ];
  const tab = tabs.find(([t]) => t === params.get("tab"))?.[0] ?? "overview";
  const refresh = () => void qc.invalidateQueries({ queryKey: ["my-businesses"] });

  if (mine.isLoading) return <Skeleton className="h-96" />;
  if (!b) return <Alert tone="danger">This business is not among your businesses.</Alert>;
  const st = BUSINESS_STATUS[b.status];

  return (
    <>
      <PageTitle
        title={b.name}
        text={b.business_type_display}
        action={
          <Link href={routes.business(b.slug)} className="inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-700 hover:underline">
            <ExternalLink className="size-4" aria-hidden="true" /> View storefront
          </Link>
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Badge tone={st.tone}>{st.label}</Badge>
        {b.status === "draft" && canManage && (
          <Link href={`/dashboard/business/${b.id}?tab=verification`} className="text-sm font-semibold text-emerald-700 hover:underline">Get verified</Link>
        )}
      </div>
      {params.get("created") === "1" && <Alert tone="success" className="mb-4">Business created. Add your logo and banner below, then ask ESOKONI to verify it.</Alert>}
      <div role="tablist" className="mb-5 flex gap-1 overflow-x-auto rounded-control bg-surface p-1">
        {tabs.map(([t, label]) => (
          <button
            suppressHydrationWarning
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            onClick={() => router.replace(`/dashboard/business/${b.id}?tab=${t}`, { scroll: false })}
            className={cn("shrink-0 rounded-[8px] px-3 py-2 text-sm font-semibold", tab === t ? "bg-white text-navy-800 shadow-card" : "text-muted hover:text-navy-800")}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === "overview" && <Overview b={b} />}
      {tab === "profile" && <BusinessForm key={b.id} business={b} limited={!canManage} onSaved={refresh} />}
      {tab === "team" && <BusinessTeam businessId={b.id} canManage={canManage} isOwner={role === "owner"} />}
      {tab === "verification" && <BusinessVerification business={b} onChange={refresh} />}
      {tab === "activity" && <ActivityLog id={b.id} />}
    </>
  );
}

export default function BusinessDashboardPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96" />}>
      <BusinessDashboard />
    </Suspense>
  );
}
