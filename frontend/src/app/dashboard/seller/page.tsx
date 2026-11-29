"use client";

import { useQuery } from "@tanstack/react-query";
import { AlarmClock, Eye, Inbox, Megaphone, PlusCircle } from "lucide-react";
import Link from "next/link";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { STATUS_TONE, type ListingStatus } from "@/components/seller/types";
import { Badge, ButtonLink, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";

type Perf = {
  totals: { impressions: number; views: number; contacts: number; click_rate: number | null };
  adverts: { reference: string; title: string; status: string; impressions: number; views: number; contacts: number }[];
};
type Summary = { by_status: Record<ListingStatus, number>; total: number; expiring_soon: number; total_views: number; inquiries: number; new_inquiries: number };

const LABEL: Record<ListingStatus, string> = {
  published: "Live", pending: "Waiting for review", draft: "Drafts", rejected: "Needs changes", expired: "Expired",
  sold: "Sold", suspended: "Suspended", archived: "Archived",
};

export default function SellerOverview() {
  const { user } = useSession();
  const { data: s, isLoading } = useQuery({ queryKey: ["my-listings", "summary", user?.id], enabled: Boolean(user), queryFn: () => api.get<Summary>("my/listings/summary/") });
  const perf = useQuery({ queryKey: ["insights-summary", user?.id], enabled: Boolean(user), queryFn: () => api.get<Perf>("insights/summary/", { days: 30 }) });

  const tiles = [
    { label: "Live adverts", value: s?.by_status.published, icon: Megaphone, href: "/dashboard/seller/adverts?status=published" },
    { label: "Views", value: s?.total_views, icon: Eye },
    { label: "Enquiries", value: s?.inquiries, icon: Inbox, href: "/dashboard/seller/enquiries", note: s?.new_inquiries ? `${s.new_inquiries} new` : "" },
    { label: "Ending within 7 days", value: s?.expiring_soon, icon: AlarmClock, href: "/dashboard/seller/adverts?status=expiring" },
  ];

  return (
    <>
      <PageTitle title="Selling" text="How your adverts are doing." action={<ButtonLink href="/post-advertisement" icon={<PlusCircle className="size-4" />}>Post an advert</ButtonLink>} />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map(({ label, value, icon: Icon, href, note }) => {
          const body = (
            <>
              <Icon className="size-5 text-emerald-700" aria-hidden="true" />
              <div className="mt-3 text-2xl font-extrabold text-navy-800">{isLoading ? <Skeleton className="h-7 w-10" /> : (value ?? 0).toLocaleString("en-UG")}</div>
              <p className="text-sm text-muted">{label}</p>
              {note && <p className="text-xs font-semibold text-gold-700">{note}</p>}
            </>
          );
          return href ? (
            <Link key={label} href={href} className="rounded-card border border-line bg-white p-4 shadow-card hover:border-emerald-600">{body}</Link>
          ) : (
            <div key={label} className="rounded-card border border-line bg-white p-4 shadow-card">{body}</div>
          );
        })}
      </div>

      {perf.data && (
        <div className="mt-6 rounded-card border border-line bg-white p-5 shadow-card">
          <h2 className="font-bold text-navy-800">Last 30 days</h2>
          <p className="mt-1 text-sm text-muted">
            Your adverts were shown {perf.data.totals.impressions.toLocaleString("en-UG")} times, opened {perf.data.totals.views.toLocaleString("en-UG")} times
            {perf.data.totals.click_rate !== null ? ` (${perf.data.totals.click_rate}%)` : ""} and brought{" "}
            <span className="font-bold text-emerald-700">{perf.data.totals.contacts} buyer contacts</span>.
          </p>
          {perf.data.adverts.length > 0 && (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[28rem] text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-muted">
                    <th className="py-2 font-medium">Advert</th>
                    <th className="py-2 text-right font-medium">Shown</th>
                    <th className="py-2 text-right font-medium">Opened</th>
                    <th className="py-2 text-right font-medium">Contacts</th>
                  </tr>
                </thead>
                <tbody>
                  {perf.data.adverts.slice(0, 8).map((a) => (
                    <tr key={a.reference} className="border-b border-line last:border-0">
                      <td className="py-2">
                        <Link href={`/dashboard/seller/adverts/${a.reference}/results`} className="font-semibold text-navy-800 hover:underline">{a.title}</Link>
                      </td>
                      <td className="py-2 text-right">{a.impressions}</td>
                      <td className="py-2 text-right">{a.views}</td>
                      <td className="py-2 text-right font-bold text-emerald-700">{a.contacts}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {s && (
        <div className="mt-6 rounded-card border border-line bg-white p-5 shadow-card">
          <h2 className="font-bold text-navy-800">All your adverts ({s.total})</h2>
          <ul className="mt-3 flex flex-wrap gap-2">
            {(Object.keys(LABEL) as ListingStatus[]).filter((k) => s.by_status[k]).map((k) => (
              <li key={k}>
                <Link href={`/dashboard/seller/adverts?status=${k}`}>
                  <Badge tone={STATUS_TONE[k]}>{LABEL[k]}: {s.by_status[k]}</Badge>
                </Link>
              </li>
            ))}
          </ul>
          {s.by_status.rejected > 0 && (
            <p className="mt-3 text-sm text-danger">
              {s.by_status.rejected} advert{s.by_status.rejected > 1 ? "s need" : " needs"} changes before it can go live.{" "}
              <Link href="/dashboard/seller/adverts?status=rejected" className="font-semibold underline">See why</Link>
            </p>
          )}
          {s.total === 0 && <p className="mt-2 text-sm text-muted">You have not posted any adverts yet. It is free and takes a few minutes.</p>}
        </div>
      )}
    </>
  );
}
