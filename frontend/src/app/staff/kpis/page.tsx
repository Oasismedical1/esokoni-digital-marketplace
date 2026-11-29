"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Alert, Card, Skeleton } from "@/components/ui";
import { ApiError, api } from "@/services/api";
import { formatMoney } from "@/utils/format";

type Kpis = {
  month: string;
  currency: string;
  listings: { live_now: number; new: number };
  users: { new: number };
  buyers: { inquiries: number; contact_clicks: number; advert_views: number; impressions: number };
  money: {
    revenue: number;
    invoices_paid: number;
    by_kind: Record<string, number>;
    paying_advertisers: number;
    average_per_advertiser: number;
    renewal_rate: number | null;
    monthly_costs: number;
    break_even_progress: number | null;
    result: number;
  };
  quality: { reports: number; fraud_reports: number };
  history: { month: string; revenue: number }[];
  note: string;
};

const thisMonth = () => new Date().toISOString().slice(0, 7);
const KIND: Record<string, string> = { subscription: "Packages", promotion: "Promotions", advertising: "Banners / custom" };

/** Monthly management numbers from the 2027-2029 strategy. Staff with analytics access only. */
export default function KpiPage() {
  const [month, setMonth] = useState(thisMonth());
  const { data, isLoading, error } = useQuery({ queryKey: ["kpis", month], queryFn: () => api.get<Kpis>("admin/kpis/", { month }), retry: false });

  if (error) {
    const msg = error instanceof ApiError && (error.status === 403 || error.code === "two_factor_required") ? "This page is for ESOKONI staff with analytics access (and two-step sign-in where required)." : "Could not load the figures.";
    return <Alert tone="danger">{msg} {error instanceof ApiError && error.code === "two_factor_required" && <Link href="/auth/two-factor?next=/staff/kpis" className="font-semibold underline">Confirm sign-in</Link>}</Alert>;
  }

  const k: Kpis | undefined = data;
  const money = (n: number) => formatMoney(n, k?.currency);
  const maxRev = Math.max(1, ...(k?.history.map((h) => h.revenue) ?? [1]));
  const tiles = k
    ? [
        ["Revenue", money(k.money.revenue), `${k.money.invoices_paid} paid invoices`],
        ["Paying advertisers", k.money.paying_advertisers, `avg ${money(k.money.average_per_advertiser)}`],
        ["Renewal rate", k.money.renewal_rate === null ? "-" : `${k.money.renewal_rate}%`, "paid last month and again this month"],
        ["Break-even", k.money.break_even_progress === null ? "-" : `${k.money.break_even_progress}%`, `costs ${money(k.money.monthly_costs)}`],
        ["Live adverts", k.listings.live_now, `${k.listings.new} new this month`],
        ["New accounts", k.users.new, ""],
        ["Buyer contacts", k.buyers.contact_clicks + k.buyers.inquiries, `${k.buyers.inquiries} enquiries`],
        ["Fraud reports", k.quality.fraud_reports, `${k.quality.reports} reports in all`],
      ]
    : [];

  return (
    <>
      <PageTitle
        title="Management KPIs"
        text="Reviewed monthly, as set out in the ESOKONI 2027-2029 strategy."
        action={
          <label className="flex items-center gap-2 text-sm">
            <span className="text-muted">Month</span>
            <input suppressHydrationWarning type="month" value={month} max={thisMonth()} onChange={(e) => e.target.value && setMonth(e.target.value)} className="h-9 rounded-control border border-line bg-white px-2" />
          </label>
        }
      />
      {isLoading || !k ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {tiles.map(([label, value, note]) => (
              <div key={String(label)} className="rounded-card border border-line bg-white p-4 shadow-card">
                <p className="text-sm text-muted">{label}</p>
                <p className="mt-1 text-xl font-extrabold text-navy-800">{value}</p>
                {note && <p className="text-xs text-muted">{note}</p>}
              </div>
            ))}
          </div>

          <Card className="mt-5 p-5">
            <h2 className="font-bold text-navy-800">Result this month: <span className={k.money.result >= 0 ? "text-emerald-700" : "text-danger"}>{money(k.money.result)}</span></h2>
            <p className="text-sm text-muted">Revenue minus the monthly cost budget (ESOKONI_MONTHLY_COSTS).</p>
            <div className="mt-3 h-3 overflow-hidden rounded-full bg-surface" role="img" aria-label={`Break-even progress ${k.money.break_even_progress ?? 0}%`}>
              <div className="h-full rounded-full bg-emerald-600" style={{ width: `${Math.min(100, k.money.break_even_progress ?? 0)}%` }} />
            </div>
            <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-1 text-sm">
              {Object.entries(k.money.by_kind).map(([kind, v]) => (
                <li key={kind}><span className="text-muted">{KIND[kind] ?? kind}:</span> <span className="font-semibold">{money(v)}</span></li>
              ))}
            </ul>
          </Card>

          <Card className="mt-5 p-5">
            <h2 className="mb-3 font-bold text-navy-800">Revenue, last 6 months</h2>
            <div className="flex h-40 items-end gap-3">
              {k.history.map((h) => (
                <div key={h.month} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
                  <span className="text-[11px] font-semibold text-navy-800">{Math.round(h.revenue / 1000)}k</span>
                  <div className="w-full rounded-t bg-navy-700" style={{ height: `${(h.revenue / maxRev) * 100}%`, minHeight: 2 }} title={money(h.revenue)} />
                  <span className="text-[11px] text-muted">{h.month.slice(5)}/{h.month.slice(2, 4)}</span>
                </div>
              ))}
            </div>
          </Card>
          <p className="mt-4 text-xs text-muted">
            {k.note} Adverts shown {k.buyers.impressions.toLocaleString("en-UG")} times and opened {k.buyers.advert_views.toLocaleString("en-UG")} times this month.{" "}
            <Link href="/staff/advertising" className="font-semibold text-emerald-700 hover:underline">Advertising sales</Link>
          </p>
        </>
      )}
    </>
  );
}
