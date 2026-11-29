"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, MessageCircle, Phone, ShieldAlert, ShoppingBag, Star, Store, Truck, XCircle } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Alert, Badge, Button, Card, Field, Skeleton, Textarea } from "@/components/ui";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";
import { formatMoney } from "@/utils/format";

import { ORDER_TONE, statusText } from "./status";
import type { Order, OrderAction } from "./types";

function when(iso: string | null) {
  return iso ? new Date(iso).toLocaleString("en-UG", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
}

function wa(phone: string) {
  const digits = phone.replace(/\D/g, "");
  return `https://wa.me/${digits.startsWith("0") ? `256${digits.slice(1)}` : digits}`;
}

/** One order, for the buyer or the seller: details, the next step, the history and the rating. */
export function OrderDetail({ reference }: { reference: string }) {
  const qc = useQueryClient();
  const key = ["order", reference];
  const { data: o, isLoading, error } = useQuery({ queryKey: key, refetchInterval: 20_000, queryFn: () => api.get<Order>(`orders/${reference}/`) });
  const [busy, setBusy] = useState<OrderAction | null>(null);
  const [problem, setProblem] = useState("");
  const [asking, setAsking] = useState<"decline" | "cancel" | null>(null);
  const [reason, setReason] = useState("");
  const [stars, setStars] = useState(0);
  const [comment, setComment] = useState("");

  if (isLoading) return <Skeleton className="h-96" />;
  if (error || !o) return <Alert tone="danger">This order could not be found.</Alert>;

  async function run(action: OrderAction, body?: Record<string, unknown>) {
    setBusy(action);
    setProblem("");
    try {
      const fresh = await api.post<Order>(`orders/${reference}/${action}/`, body ?? {});
      qc.setQueryData(key, fresh);
      setAsking(null);
      setReason("");
      void qc.invalidateQueries({ queryKey: ["orders"] });
      void qc.invalidateQueries({ queryKey: ["orders-summary"] });
      void qc.invalidateQueries({ queryKey: ["conversation"] });
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "That did not work. Please try again.");
    } finally {
      setBusy(null);
    }
  }

  const can = (a: OrderAction) => o.actions.includes(a);
  const pickup = o.fulfilment === "pickup";

  return (
    <>
      <PageTitle
        title={`Order ${o.reference}`}
        text={`${o.role === "seller" ? `From ${o.other_party.name}` : `Seller: ${o.other_party.name}`} · placed ${when(o.created_at)}`}
        action={<Badge tone={ORDER_TONE[o.status]}>{statusText(o.status, o.role, o.fulfilment)}</Badge>}
      />

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex gap-3">
              {o.listing?.photo ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={o.listing.photo} alt="" className="size-20 shrink-0 rounded-control object-cover" />
              ) : (
                <span className="grid size-20 shrink-0 place-items-center rounded-control bg-surface">
                  <ShoppingBag className="size-7 text-muted" aria-hidden="true" />
                </span>
              )}
              <div className="min-w-0">
                <p className="font-bold text-navy-800">{o.title}</p>
                {o.listing && (
                  <Link href={routes.listing(o.listing.public_reference, o.listing.title)} className="text-sm font-semibold text-emerald-700 hover:underline">
                    See the advert
                  </Link>
                )}
              </div>
            </div>
            <dl className="mt-4 space-y-1.5 text-sm">
              <div className="flex justify-between"><dt className="text-muted">Quantity</dt><dd>{o.quantity}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Price each</dt><dd>{o.unit_price === null ? "to be agreed" : formatMoney(o.unit_price, o.currency)}</dd></div>
              {o.fulfilment === "delivery" && (
                <div className="flex justify-between"><dt className="text-muted">Delivery</dt><dd>{o.delivery_fee === null ? "agreed with the seller" : Number(o.delivery_fee) === 0 ? "free" : formatMoney(o.delivery_fee, o.currency)}</dd></div>
              )}
              <div className="flex justify-between border-t border-line pt-1.5 font-bold text-navy-800"><dt>Total</dt><dd>{o.total === null ? "to be agreed" : formatMoney(o.total, o.currency)}</dd></div>
            </dl>
            <p className="mt-3 text-xs text-muted">Paid to the seller on {pickup ? "pickup" : "delivery"}. ESOKONI does not take payment for orders.</p>
          </Card>

          <Card className="p-5 text-sm">
            <h2 className="flex items-center gap-2 font-bold text-navy-800">
              {pickup ? <Store className="size-4" aria-hidden="true" /> : <Truck className="size-4" aria-hidden="true" />}
              {pickup ? "Pickup from the seller" : "Delivery"}
            </h2>
            {!pickup && <p className="mt-1 text-ink">{[o.address, o.district?.name].filter(Boolean).join(", ")}</p>}
            {o.note && <p className="mt-2 whitespace-pre-line rounded-control bg-surface p-2.5 text-ink">Note: {o.note}</p>}
            {o.role === "seller" && (
              <div className="mt-3 flex flex-wrap gap-2">
                <a href={`tel:${o.phone}`} className="inline-flex h-10 items-center gap-2 rounded-control border border-navy-200 px-3 font-semibold text-navy-800 hover:bg-navy-50">
                  <Phone className="size-4" aria-hidden="true" /> {o.phone}
                </a>
                <a href={wa(o.phone)} target="_blank" rel="noopener noreferrer" className="inline-flex h-10 items-center gap-2 rounded-control border border-navy-200 px-3 font-semibold text-navy-800 hover:bg-navy-50">
                  <MessageCircle className="size-4" aria-hidden="true" /> WhatsApp
                </a>
              </div>
            )}
            {o.decline_reason && <p className="mt-3 text-danger">Declined: {o.decline_reason}</p>}
            {o.cancel_reason && <p className="mt-3 text-muted">Cancelled: {o.cancel_reason}</p>}
          </Card>

          {o.events && o.events.length > 0 && (
            <Card className="p-5">
              <h2 className="font-bold text-navy-800">History</h2>
              <ol className="mt-3 space-y-3 border-l-2 border-line pl-4">
                {o.events.map((e, i) => (
                  <li key={i} className="relative text-sm">
                    <span className="absolute -left-[1.4rem] top-1 size-3 rounded-full bg-emerald-600 ring-2 ring-white" aria-hidden="true" />
                    <p className="font-semibold text-navy-800">{e.label}</p>
                    <p className="text-xs text-muted">{e.actor_name} · {when(e.created_at)}</p>
                    {e.note && <p className="text-ink">{e.note}</p>}
                  </li>
                ))}
              </ol>
            </Card>
          )}
        </div>

        <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
          <Card className="space-y-2 p-5">
            <h2 className="font-bold text-navy-800">{o.actions.length ? "Next step" : "Order"}</h2>
            {problem && <Alert tone="danger">{problem}</Alert>}
            {can("accept") && (
              <Button className="w-full" loading={busy === "accept"} icon={<CheckCircle2 className="size-4" aria-hidden="true" />} onClick={() => run("accept")}>
                Accept order
              </Button>
            )}
            {can("ready") && (
              <Button className="w-full" variant="secondary" loading={busy === "ready"} onClick={() => run("ready")}>
                {pickup ? "Ready for pickup" : "On the way"}
              </Button>
            )}
            {can("delivered") && (
              <Button className="w-full" variant="outline" loading={busy === "delivered"} onClick={() => run("delivered")}>
                Handed over to the buyer
              </Button>
            )}
            {can("complete") && (
              <Button className="w-full" loading={busy === "complete"} icon={<CheckCircle2 className="size-4" aria-hidden="true" />} onClick={() => run("complete")}>
                I received it
              </Button>
            )}
            {(can("decline") || can("cancel")) && !asking && (
              <Button className="w-full" variant="ghost" icon={<XCircle className="size-4" aria-hidden="true" />} onClick={() => setAsking(can("decline") ? "decline" : "cancel")}>
                {can("decline") ? "Decline order" : "Cancel order"}
              </Button>
            )}
            {asking && (
              <div className="space-y-2 rounded-control bg-surface p-3">
                <Field label={asking === "decline" ? "Why? The buyer will see this." : "Why are you cancelling? (optional)"} htmlFor="order-reason">
                  <Textarea id="order-reason" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={255} className="min-h-20"
                    placeholder={asking === "decline" ? "e.g. Out of stock, we do not deliver there" : "e.g. Found one nearer"} />
                </Field>
                <div className="flex gap-2">
                  <Button size="sm" variant="danger" loading={busy === asking} onClick={() => run(asking, { reason })}>
                    {asking === "decline" ? "Decline" : "Cancel order"}
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setAsking(null)}>Back</Button>
                </div>
              </div>
            )}
            {o.actions.length === 0 && <p className="text-sm text-muted">Nothing more to do on this order.</p>}
            {o.conversation && (
              <Link href={`/messages/${o.conversation}`} className="flex h-11 items-center justify-center gap-2 rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50">
                <MessageCircle className="size-4" aria-hidden="true" /> Chat about this order
              </Link>
            )}
          </Card>

          {can("review") && (
            <Card className="space-y-3 p-5">
              <h2 className="font-bold text-navy-800">Rate the seller</h2>
              <div className="flex gap-1" role="radiogroup" aria-label="Stars">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button suppressHydrationWarning key={n} type="button" role="radio" aria-checked={stars === n} aria-label={`${n} star${n > 1 ? "s" : ""}`} onClick={() => setStars(n)} className="p-1">
                    <Star className={`size-7 ${n <= stars ? "fill-gold-500 text-gold-500" : "text-line"}`} aria-hidden="true" />
                  </button>
                ))}
              </div>
              <Textarea value={comment} onChange={(e) => setComment(e.target.value)} maxLength={500} className="min-h-20" placeholder="How was the seller? (optional)" aria-label="Comment" />
              <Button className="w-full" disabled={!stars} loading={busy === "review"} onClick={() => run("review", { rating: stars, comment })}>
                Send rating
              </Button>
            </Card>
          )}
          {o.review && (
            <Card className="p-5 text-sm">
              <p className="font-bold text-navy-800">{o.role === "buyer" ? "Your rating" : "The buyer's rating"}</p>
              <p className="mt-1 text-gold-700" aria-label={`${o.review.rating} stars`}>{"★".repeat(o.review.rating)}{"☆".repeat(5 - o.review.rating)}</p>
              {o.review.comment && <p className="mt-1 text-ink">{o.review.comment}</p>}
            </Card>
          )}

          <p className="flex items-start gap-2 text-xs text-muted">
            <ShieldAlert className="size-4 shrink-0 text-gold-700" aria-hidden="true" />
            Check the item before you pay. Never send money in advance to someone you have not met.
          </p>
        </aside>
      </div>
    </>
  );
}
