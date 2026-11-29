"use client";

import { MessageCircle, Minus, PartyPopper, Plus, ShoppingBag, Store, Truck, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import { Alert, Button, Field, Input, Select, Textarea } from "@/components/ui";
import { useDistricts } from "@/hooks/useDistricts";
import { useSession } from "@/hooks/useSession";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";
import { formatMoney } from "@/utils/format";

import type { Order, OrderingInfo } from "./types";

type Props = {
  reference: string;
  title: string;
  price: string | null;
  currency: string;
  sellerId: number;
  ordering: OrderingInfo;
};

/** "Order online" box on the advert page. The order goes to the seller's ESOKONI Messages. */
export function OrderBox({ reference, title, price, currency, sellerId, ordering }: Props) {
  const { user } = useSession();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const mine = Boolean(user && user.id === sellerId);
  const fee = ordering.delivery_fee === null ? null : Number(ordering.delivery_fee);

  return (
    <div className="rounded-card border border-emerald-200 bg-emerald-50/60 p-4">
      <p className="flex items-center gap-2 font-bold text-navy-800">
        <ShoppingBag className="size-5 text-emerald-700" aria-hidden="true" /> Order online
      </p>
      <ul className="mt-2 space-y-1 text-sm text-ink">
        <li>{ordering.in_stock === 1 ? "1 in stock" : `${ordering.in_stock.toLocaleString("en-UG")} in stock`}</li>
        {ordering.pickup && (
          <li className="flex items-center gap-1.5">
            <Store className="size-4 text-muted" aria-hidden="true" /> Pickup from the seller
          </li>
        )}
        {ordering.delivery && (
          <li className="flex items-center gap-1.5">
            <Truck className="size-4 text-muted" aria-hidden="true" />
            Delivery{ordering.delivery_areas ? ` to ${ordering.delivery_areas}` : ""}
            {fee === null ? " (fee agreed with the seller)" : fee === 0 ? " (free)" : ` (${formatMoney(fee, currency)})`}
          </li>
        )}
        <li className="text-muted">Pay the seller on {ordering.pickup && ordering.delivery ? "pickup or delivery" : ordering.pickup ? "pickup" : "delivery"}.</li>
      </ul>
      <div className="mt-3">
        {mine ? (
          <p className="text-sm text-muted">Buyers can order this advert online. Orders arrive in your Messages.</p>
        ) : user ? (
          <Button className="w-full" icon={<ShoppingBag className="size-4" aria-hidden="true" />} onClick={() => setOpen(true)}>
            Order now
          </Button>
        ) : (
          <Link href={routes.login(path)} className="flex h-11 items-center justify-center gap-2 rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
            <ShoppingBag className="size-4" aria-hidden="true" /> Sign in to order
          </Link>
        )}
      </div>
      {open && <OrderDialog onClose={() => setOpen(false)} reference={reference} title={title} price={price} currency={currency} ordering={ordering} />}
    </div>
  );
}

function OrderDialog({ onClose, reference, title, price, currency, ordering }: Omit<Props, "sellerId"> & { onClose: () => void }) {
  const { user } = useSession();
  const { data: districts } = useDistricts();
  const [qty, setQty] = useState(1);
  const [fulfilment, setFulfilment] = useState<"pickup" | "delivery">(ordering.pickup ? "pickup" : "delivery");
  const [district, setDistrict] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState(user?.phone_number || "");
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState("");
  const [done, setDone] = useState<Order | null>(null);

  useEffect(() => {
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      document.removeEventListener("keydown", onKey);
    };
  }, [onClose]);

  const unit = price === null || ordering.price_agreed_later ? null : Number(price);
  const fee = fulfilment === "delivery" && ordering.delivery_fee !== null ? Number(ordering.delivery_fee) : 0;
  const total = unit === null ? null : unit * qty + fee;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setProblem("");
    if (fulfilment === "delivery" && (!district || address.trim().length < 4)) {
      setProblem("Choose your district and give a delivery address.");
      return;
    }
    setSending(true);
    try {
      const order = await api.post<Order>("orders/", {
        listing: reference,
        quantity: qty,
        fulfilment,
        district: fulfilment === "delivery" ? Number(district) : null,
        address: fulfilment === "delivery" ? address.trim() : "",
        phone: phone.trim(),
        note: note.trim(),
      });
      setDone(order);
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "The order could not be sent. Please try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-navy-900/50 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label="Order">
      <div className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:rounded-card">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-extrabold text-navy-800">{done ? "Order sent" : "Order"}</h2>
            <p className="line-clamp-2 text-sm text-muted">{title}</p>
          </div>
          <button suppressHydrationWarning type="button" onClick={onClose} aria-label="Close" className="grid size-9 place-items-center rounded-full text-muted hover:bg-surface">
            <X className="size-5" aria-hidden="true" />
          </button>
        </div>

        {done ? (
          <div className="relative mt-4 text-center">
            <Fireworks />
            <span className="mx-auto grid size-14 place-items-center rounded-full bg-emerald-700 text-white">
              <PartyPopper className="size-7" aria-hidden="true" />
            </span>
            <p className="mt-3 font-bold text-navy-800">Thank you{user?.first_name ? `, ${user.first_name}` : ""}! Your order {done.reference} is with the seller.</p>
            <p className="mt-1 text-sm text-muted">
              The seller will accept it in your ESOKONI Messages, or call you on {done.phone}. You pay the seller on {done.fulfilment === "delivery" ? "delivery" : "pickup"}.
            </p>
            <div className="mt-4 grid gap-2 sm:grid-cols-2">
              <Link href={`/dashboard/orders/${done.reference}`} className="flex h-11 items-center justify-center rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
                View order
              </Link>
              {done.conversation && (
                <Link href={`/messages/${done.conversation}`} className="flex h-11 items-center justify-center gap-2 rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50">
                  <MessageCircle className="size-4" aria-hidden="true" /> Open messages
                </Link>
              )}
            </div>
          </div>
        ) : (
          <form onSubmit={submit} className="mt-4 space-y-4">
            <Field label="How many?">
              <div className="flex items-center gap-3">
                <button suppressHydrationWarning type="button" aria-label="One less" disabled={qty <= 1} onClick={() => setQty(Math.max(1, qty - 1))} className="grid size-11 place-items-center rounded-control border border-line text-navy-800 hover:bg-navy-50 disabled:opacity-40">
                  <Minus className="size-4" aria-hidden="true" />
                </button>
                <span className="min-w-10 text-center text-lg font-bold text-navy-800" aria-live="polite">{qty}</span>
                <button suppressHydrationWarning type="button" aria-label="One more" disabled={qty >= ordering.max_quantity} onClick={() => setQty(Math.min(ordering.max_quantity, qty + 1))} className="grid size-11 place-items-center rounded-control border border-line text-navy-800 hover:bg-navy-50 disabled:opacity-40">
                  <Plus className="size-4" aria-hidden="true" />
                </button>
                <span className="text-sm text-muted">up to {ordering.max_quantity}</span>
              </div>
            </Field>

            {ordering.pickup && ordering.delivery && (
              <fieldset>
                <legend className="mb-1.5 text-sm font-medium text-navy-800">Pickup or delivery?</legend>
                <div className="grid grid-cols-2 gap-2">
                  {(["pickup", "delivery"] as const).map((f) => (
                    <label key={f} className={`flex cursor-pointer items-center gap-2 rounded-control border p-3 text-sm font-semibold ${fulfilment === f ? "border-emerald-600 bg-emerald-50 text-emerald-800" : "border-line text-navy-800"}`}>
                      <input suppressHydrationWarning type="radio" name="fulfilment" value={f} checked={fulfilment === f} onChange={() => setFulfilment(f)} className="accent-emerald-700" />
                      {f === "pickup" ? <Store className="size-4" aria-hidden="true" /> : <Truck className="size-4" aria-hidden="true" />}
                      {f === "pickup" ? "Pickup" : "Delivery"}
                    </label>
                  ))}
                </div>
              </fieldset>
            )}

            {fulfilment === "delivery" && (
              <>
                <Field label="District" htmlFor="order-district" required>
                  <Select id="order-district" value={district} onChange={(e) => setDistrict(e.target.value)} required>
                    <option value="">Choose your district</option>
                    {(districts ?? []).map((d) => (
                      <option key={d.id} value={d.id}>{d.name}</option>
                    ))}
                  </Select>
                </Field>
                <Field label="Delivery address" htmlFor="order-address" hint="Area, street or a landmark the rider can find." required>
                  <Input id="order-address" value={address} onChange={(e) => setAddress(e.target.value)} maxLength={255} required />
                </Field>
              </>
            )}

            <Field label="Your phone number" htmlFor="order-phone" hint="Only the seller sees it, to arrange the order." required>
              <Input id="order-phone" type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} maxLength={20} required />
            </Field>
            <Field label="Note for the seller (optional)" htmlFor="order-note">
              <Textarea id="order-note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} className="min-h-20" placeholder="Colour, size, best time to call..." />
            </Field>

            <div className="rounded-control bg-surface p-3 text-sm">
              {total === null ? (
                <p className="text-ink">The seller will confirm the price with you.</p>
              ) : (
                <>
                  <p className="flex justify-between"><span>{qty} x {formatMoney(unit, currency)}</span><span>{formatMoney((unit ?? 0) * qty, currency)}</span></p>
                  {fulfilment === "delivery" && (
                    <p className="flex justify-between text-muted">
                      <span>Delivery</span>
                      <span>{ordering.delivery_fee === null ? "agreed with the seller" : fee === 0 ? "free" : formatMoney(fee, currency)}</span>
                    </p>
                  )}
                  <p className="mt-1 flex justify-between border-t border-line pt-1 font-bold text-navy-800"><span>Total</span><span>{formatMoney(total, currency)}</span></p>
                </>
              )}
              <p className="mt-1 text-xs text-muted">Pay the seller when you get the item. Never send money in advance to a seller you do not know.</p>
            </div>

            {problem && <Alert tone="danger">{problem}</Alert>}
            <Button type="submit" className="w-full" loading={sending} icon={<ShoppingBag className="size-4" aria-hidden="true" />}>
              Send order
            </Button>
          </form>
        )}
      </div>
    </div>
  );
}
