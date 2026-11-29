"use client";

import { useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import type { Invoice, PromotionType } from "@/components/billing/types";
import { Alert, Button, ButtonLink, Card, Skeleton } from "@/components/ui";
import { cn } from "@/lib/cn";
import { ApiError, api } from "@/services/api";
import { formatMoney } from "@/utils/format";

function Promote() {
  const params = useSearchParams();
  const router = useRouter();
  const listing = params.get("listing");
  const business = params.get("business");
  const target = listing ? "listing" : "business";
  const types = useQuery({ queryKey: ["promo-types", target], queryFn: () => api.get<PromotionType[]>("billing/promotion-types/", { target }) });
  const credits = useQuery({ queryKey: ["credits", business ?? "me"], queryFn: () => api.get<{ balance: number }>("billing/credits/", { business: business ?? undefined }) });
  const [pick, setPick] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const chosen = types.data?.find((t) => t.code === pick);
  const balance = credits.data?.balance ?? 0;

  async function buy(useCredit: boolean) {
    if (!chosen) return;
    setBusy(true);
    setError("");
    try {
      const res = await api.post<{ invoice: Invoice | null }>("billing/promotions/", {
        type: chosen.code,
        listing: listing ?? undefined,
        business: business ?? undefined,
        use_credit: useCredit,
      });
      if (res.invoice) router.push(`/billing/checkout?invoice=${res.invoice.number}`);
      else setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not start the promotion.");
    } finally {
      setBusy(false);
    }
  }

  if (!listing && !business) return <Alert tone="danger">Choose an advert (My adverts &gt; Promote) or a business first.</Alert>;
  if (done) {
    return (
      <Card className="mx-auto max-w-lg space-y-3 p-8 text-center">
        <Fireworks />
        <h1 className="text-2xl font-extrabold text-navy-800">Promotion started 🎉</h1>
        <p className="text-muted">{chosen?.name} runs for {chosen?.duration_days} days.</p>
        <ButtonLink href={listing ? "/dashboard/seller/adverts" : `/dashboard/business/${business}`}>Done</ButtonLink>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="flex items-center gap-2 text-2xl font-extrabold text-navy-800">
        <Sparkles className="size-6 text-gold-600" aria-hidden="true" /> {listing ? `Promote advert ${listing}` : "Promote your business"}
      </h1>
      <p className="mt-1 text-muted">More buyers see promoted adverts first. You have {balance} featured credit{balance === 1 ? "" : "s"}.</p>
      {types.isLoading ? (
        <Skeleton className="mt-5 h-48" />
      ) : !types.data?.length ? (
        <Alert className="mt-5">No promotions are available right now.</Alert>
      ) : (
        <div role="radiogroup" className="mt-5 grid gap-3 sm:grid-cols-2">
          {types.data.map((t) => (
            <button
              suppressHydrationWarning
              key={t.code}
              type="button"
              role="radio"
              aria-checked={pick === t.code}
              onClick={() => setPick(t.code)}
              className={cn("rounded-card border-2 bg-white p-4 text-left shadow-card", pick === t.code ? "border-emerald-600" : "border-line hover:border-navy-200")}
            >
              <span className="block font-bold text-navy-800">{t.name}</span>
              <span className="block text-sm font-semibold text-emerald-700">{Number(t.price) > 0 ? formatMoney(t.price) : "Free"} · {t.duration_days} days</span>
              {t.description && <span className="mt-1 block text-sm text-muted">{t.description}</span>}
              {t.can_use_credit && <span className="mt-1 block text-xs text-gold-700">Can be paid with 1 featured credit</span>}
            </button>
          ))}
        </div>
      )}
      {error && <Alert tone="danger" className="mt-4">{error}</Alert>}
      {chosen && (
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          {chosen.can_use_credit && balance > 0 && (
            <Button variant="gold" onClick={() => void buy(true)} loading={busy}>Use 1 credit</Button>
          )}
          <Button onClick={() => void buy(false)} loading={busy}>{Number(chosen.price) > 0 ? `Pay ${formatMoney(chosen.price)}` : "Start"}</Button>
        </div>
      )}
    </div>
  );
}

export default function PromotePage() {
  return (
    <Suspense fallback={<Skeleton className="mx-auto h-64 max-w-2xl" />}>
      <Promote />
    </Suspense>
  );
}
