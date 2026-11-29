"use client";

import { useQuery } from "@tanstack/react-query";
import { Eye, Heart, MessageCircle, MousePointerClick, Phone, Share2, Sparkles, TrendingUp } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { DailyBars } from "@/components/insights/DailyBars";
import type { ListingReport, Totals } from "@/components/insights/types";
import { Alert, ButtonLink, Card, Skeleton } from "@/components/ui";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";

function change(now: number, before: number) {
  if (!before) return now ? "new" : "-";
  const pct = Math.round(((now - before) / before) * 100);
  return `${pct >= 0 ? "+" : ""}${pct}%`;
}

function Compare({ label, during, before }: { label: string; during: number; before: number }) {
  const c = change(during, before);
  return (
    <div className="rounded-control bg-surface p-3">
      <p className="text-xs text-muted">{label}</p>
      <p className="text-lg font-bold text-navy-800">{during}</p>
      <p className={cn("text-xs font-semibold", c.startsWith("+") || c === "new" ? "text-emerald-700" : c.startsWith("-") && c !== "-" ? "text-danger" : "text-muted")}>
        {c} <span className="font-normal text-muted">vs {before} before</span>
      </p>
    </div>
  );
}

export default function AdvertResults() {
  const { ref } = useParams<{ ref: string }>();
  const [days, setDays] = useState(30);
  const { data, isLoading, error } = useQuery({ queryKey: ["insights", ref, days], queryFn: () => api.get<ListingReport>(`insights/listings/${ref}/`, { days }) });

  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !data) return <Alert tone="danger">The results for this advert could not be loaded.</Alert>;
  const t: Totals = data.totals;
  const tiles = [
    { label: "Shown in results", value: t.impressions, icon: TrendingUp },
    { label: "Advert opened", value: t.views, icon: Eye, note: t.click_rate !== null ? `${t.click_rate}% of those who saw it` : "" },
    { label: "WhatsApp clicks", value: t.whatsapp_clicks, icon: MessageCircle },
    { label: "Calls / phone shown", value: t.call_clicks + t.contact_reveals, icon: Phone },
    { label: "Enquiries", value: t.inquiries, icon: MousePointerClick },
    { label: "Saved", value: t.saves, icon: Heart },
    { label: "Shared", value: t.shares, icon: Share2 },
  ];

  return (
    <>
      <PageTitle
        title="Advert results"
        text={`${data.title} · ${data.reference}`}
        action={
          <div className="flex gap-2">
            {data.status === "published" && <ButtonLink href={`/billing/promote?listing=${data.reference}`} variant="gold" icon={<Sparkles className="size-4" />}>Promote</ButtonLink>}
            {data.status === "published" && <ButtonLink href={routes.listing(data.reference, data.title)} variant="outline">View advert</ButtonLink>}
          </div>
        }
      />
      <div className="mb-4 flex gap-1.5">
        {[7, 30, 90].map((d) => (
          <button
            suppressHydrationWarning
            key={d}
            type="button"
            onClick={() => setDays(d)}
            className={cn("rounded-full border px-3 py-1.5 text-sm font-semibold", days === d ? "border-navy-800 bg-navy-800 text-white" : "border-line bg-white text-navy-800")}
          >
            Last {d} days
          </button>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map(({ label, value, icon: Icon, note }) => (
          <div key={label} className="rounded-card border border-line bg-white p-4 shadow-card">
            <Icon className="size-5 text-emerald-700" aria-hidden="true" />
            <p className="mt-2 text-2xl font-extrabold text-navy-800">{value.toLocaleString("en-UG")}</p>
            <p className="text-sm text-muted">{label}</p>
            {note && <p className="text-xs text-muted">{note}</p>}
          </div>
        ))}
        <div className="rounded-card border border-emerald-200 bg-emerald-50 p-4">
          <p className="text-sm font-semibold text-emerald-800">Buyer contacts</p>
          <p className="mt-2 text-3xl font-extrabold text-emerald-800">{t.contacts}</p>
          <p className="text-xs text-emerald-800">WhatsApp, calls, phone shown and enquiries together</p>
        </div>
      </div>

      <Card className="mt-5 p-5">
        <h2 className="mb-3 font-bold text-navy-800">Day by day</h2>
        <DailyBars series={data.series} />
      </Card>

      {data.promotions.length > 0 && (
        <section className="mt-6">
          <h2 className="mb-3 flex items-center gap-2 text-lg font-bold text-navy-800">
            <Sparkles className="size-5 text-gold-600" aria-hidden="true" /> What your promotions did
          </h2>
          <div className="space-y-3">
            {data.promotions.map((p) => (
              <Card key={p.id} className="p-4">
                <p className="font-semibold text-navy-800">{p.name}</p>
                <p className="text-xs text-muted">
                  {new Date(p.starts).toLocaleDateString("en-UG", { day: "numeric", month: "short" })}
                  {p.ends ? ` - ${new Date(p.ends).toLocaleDateString("en-UG", { day: "numeric", month: "short" })}` : ""} · compared with the {p.days} days before
                </p>
                <div className="mt-3 grid grid-cols-3 gap-2">
                  <Compare label="Shown" during={p.during.impressions} before={p.before.impressions} />
                  <Compare label="Opened" during={p.during.views} before={p.before.views} />
                  <Compare label="Contacts" during={p.during.contacts} before={p.before.contacts} />
                </div>
              </Card>
            ))}
          </div>
        </section>
      )}

      <p className="mt-6 text-sm text-muted">
        Since the advert started: {data.all_time.views.toLocaleString("en-UG")} opens and {data.all_time.contacts} buyer contacts.
        {data.expires_at && ` The advert runs until ${new Date(data.expires_at).toLocaleDateString("en-UG", { day: "numeric", month: "long" })}.`}{" "}
        <Link href="/dashboard/seller/adverts" className="font-semibold text-emerald-700 hover:underline">Back to my adverts</Link>
      </p>
    </>
  );
}
