import { Check, Sparkles } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import type { Plan, PromotionType } from "@/components/billing/types";
import { Container } from "@/components/ui";
import { cn } from "@/lib/cn";
import { serverFetch } from "@/lib/server-api";
import { formatMoney } from "@/utils/format";

type Props = { searchParams: Promise<Record<string, string | undefined>> };

export const metadata: Metadata = {
  title: "Seller packages and promotions",
  description: "Post free adverts on ESOKONI, or choose a package for more adverts, featured placement and a business storefront. Pay by mobile money or card.",
  alternates: { canonical: "/pricing" },
};

function period(days: number) {
  if (days >= 360) return "year";
  if (days >= 28 && days <= 31) return "month";
  if (days === 7) return "week";
  return `${days} days`;
}

export default async function PricingPage({ searchParams }: Props) {
  const sp = await searchParams;
  const forBusiness = sp.for === "business";
  const [plans, promos] = await Promise.all([
    serverFetch<Plan[]>("/billing/plans/", { revalidate: 300 }).catch(() => [] as Plan[]),
    serverFetch<PromotionType[]>("/billing/promotion-types/", { revalidate: 300 }).catch(() => [] as PromotionType[]),
  ]);
  const shown = plans.filter((p) => p.subject === "any" || p.subject === (forBusiness ? "business" : "personal"));
  const biz = sp.business ? `&business=${encodeURIComponent(sp.business)}` : "";

  return (
    <Container className="py-8 pb-28 md:pb-12">
      <div className="mx-auto max-w-2xl text-center">
        <h1 className="text-3xl font-extrabold text-navy-800 sm:text-4xl">Packages for sellers</h1>
        <p className="mt-2 text-muted">Posting adverts is free. Packages give you more adverts, more photos and featured placement. Pay with MTN or Airtel mobile money, or card.</p>
        <div className="mt-5 inline-flex rounded-full bg-surface p-1 text-sm font-semibold">
          <Link href="/pricing" className={cn("rounded-full px-4 py-2", !forBusiness ? "bg-navy-800 text-white" : "text-navy-800")}>For individuals</Link>
          <Link href="/pricing?for=business" className={cn("rounded-full px-4 py-2", forBusiness ? "bg-navy-800 text-white" : "text-navy-800")}>For businesses</Link>
        </div>
      </div>

      {shown.length === 0 ? (
        <p className="mt-10 text-center text-muted">Packages are being set up. Free adverts are available now.</p>
      ) : (
        <ul className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {shown.map((p, i) => {
            const popular = !p.is_free && i === Math.min(1, shown.length - 1);
            return (
              <li key={p.code} className={cn("flex flex-col rounded-card border bg-white p-6 shadow-card", popular ? "border-emerald-600 ring-2 ring-emerald-100" : "border-line")}>
                {popular && <span className="mb-2 self-start rounded-full bg-emerald-700 px-2.5 py-0.5 text-xs font-semibold text-white">Most chosen</span>}
                <h2 className="text-xl font-extrabold text-navy-800">{p.name}</h2>
                <p className="mt-2 text-3xl font-extrabold text-navy-800">
                  {p.is_free || Number(p.price) <= 0 ? "Free" : formatMoney(p.price, p.currency)}
                  {!p.is_free && Number(p.price) > 0 && <span className="text-base font-semibold text-muted"> / {period(p.period_days)}</span>}
                </p>
                {p.description && <p className="mt-2 text-sm text-muted">{p.description}</p>}
                <ul className="mt-4 flex-1 space-y-2 text-sm">
                  <li className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />{p.max_active_listings ? `${p.max_active_listings} live adverts at a time` : "Unlimited live adverts"}</li>
                  {p.max_photos_per_listing && <li className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />{p.max_photos_per_listing} photos per advert</li>}
                  {p.featured_credits > 0 && <li className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />{p.featured_credits} featured-advert credits</li>}
                  {p.max_staff !== null && p.subject !== "personal" && <li className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />{p.max_staff} staff accounts</li>}
                  {p.promotion_discount_percent > 0 && <li className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />{p.promotion_discount_percent}% off promotions</li>}
                  {p.features.map((f) => (
                    <li key={f} className="flex gap-2"><Check className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />{f}</li>
                  ))}
                </ul>
                {p.is_free || Number(p.price) <= 0 ? (
                  <Link href="/post-advertisement" className="mt-6 flex h-11 items-center justify-center rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50">Post a free advert</Link>
                ) : (
                  <Link href={`/billing/checkout?plan=${p.code}${forBusiness ? "&for=business" : ""}${biz}`} className="mt-6 flex h-11 items-center justify-center rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
                    Choose {p.name}
                  </Link>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {promos.length > 0 && (
        <section className="mt-14">
          <h2 className="flex items-center gap-2 text-2xl font-extrabold text-navy-800">
            <Sparkles className="size-6 text-gold-600" aria-hidden="true" /> Promote one advert or your business
          </h2>
          <p className="mt-1 text-muted">Start from My adverts (Promote button) or from your business dashboard.</p>
          <ul className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {promos.map((t) => (
              <li key={t.code} className="rounded-card border border-line bg-white p-5 shadow-card">
                <p className="font-bold text-navy-800">{t.name}</p>
                <p className="text-sm font-semibold text-emerald-700">{formatMoney(t.price)} · {t.duration_days} days</p>
                {t.description && <p className="mt-2 text-sm text-muted">{t.description}</p>}
                <p className="mt-2 text-xs text-muted">{t.target === "business" ? "For verified businesses" : "For one advert"}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="mx-auto mt-12 max-w-2xl text-center text-xs text-muted">
        Payments are for ESOKONI advertising services only. ESOKONI never takes payment for goods sold by advertisers - pay sellers only after seeing the item.
      </p>
    </Container>
  );
}
