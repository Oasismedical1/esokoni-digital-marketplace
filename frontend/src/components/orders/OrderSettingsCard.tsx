"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ShoppingBag } from "lucide-react";
import { useEffect, useState } from "react";

import { Alert, Button, Card, Field, Input } from "@/components/ui";
import { ApiError, api } from "@/services/api";

import type { OrderSettings } from "./types";

/** Seller: switch online orders on for one advert, with stock, pickup and delivery. */
export function OrderSettingsCard({ reference }: { reference: string }) {
  const qc = useQueryClient();
  const key = ["order-settings", reference];
  const { data } = useQuery({ queryKey: key, queryFn: () => api.get<OrderSettings>(`orders/settings/${reference}/`) });
  const [form, setForm] = useState<OrderSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ tone: "success" | "danger"; text: string } | null>(null);

  useEffect(() => {
    if (data) setForm({ ...data, delivery_fee: data.delivery_fee ?? "" });
  }, [data]);

  if (!form) return null;
  if (!form.orderable) {
    return (
      <Card className="mt-6 p-5 text-sm text-muted">
        <p className="flex items-center gap-2 font-bold text-navy-800"><ShoppingBag className="size-4" aria-hidden="true" /> Online orders</p>
        <p className="mt-1">Online orders are for goods for sale. For property and land, vehicles, jobs, services and rentals, buyers contact you instead.</p>
      </Card>
    );
  }

  const set = <K extends keyof OrderSettings>(k: K, v: OrderSettings[K]) => setForm({ ...form, [k]: v });

  async function save() {
    if (!form) return;
    setSaving(true);
    setMsg(null);
    try {
      const fee = String(form.delivery_fee ?? "").trim();
      const fresh = await api.put<OrderSettings>(`orders/settings/${reference}/`, {
        accepts_orders: form.accepts_orders,
        pickup: form.pickup,
        delivery: form.delivery,
        delivery_fee: fee === "" ? null : fee.replace(/[^\d.]/g, ""),
        delivery_areas: form.delivery_areas,
        max_per_order: Number(form.max_per_order) || 1,
        in_stock: Number(form.in_stock) || 0,
      });
      qc.setQueryData(key, fresh);
      setMsg({ tone: "success", text: fresh.accepts_orders ? "Saved. Buyers can now order this advert online." : "Saved. Online orders are off for this advert." });
    } catch (err) {
      const text = err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not save. Please try again.";
      setMsg({ tone: "danger", text });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="mt-6 space-y-4 p-5">
      <div>
        <h2 className="flex items-center gap-2 text-lg font-bold text-navy-800"><ShoppingBag className="size-5 text-emerald-700" aria-hidden="true" /> Online orders</h2>
        <p className="text-sm text-muted">On by default for goods, with pickup. Orders arrive in your ESOKONI Messages; the buyer pays you on pickup or delivery. Untick to switch orders off for this advert.</p>
      </div>
      <label className="flex items-center gap-3 font-semibold text-navy-800">
        <input suppressHydrationWarning type="checkbox" checked={form.accepts_orders} onChange={(e) => set("accepts_orders", e.target.checked)} className="size-5 accent-emerald-700" />
        Accept online orders for this advert
      </label>
      {form.accepts_orders && (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="How many do you have?" htmlFor="os-stock" hint="Goes down when you accept an order. At 0 the advert shows as sold.">
              <Input id="os-stock" type="number" min={0} inputMode="numeric" value={form.in_stock} onChange={(e) => set("in_stock", Number(e.target.value))} />
            </Field>
            <Field label="Most per order" htmlFor="os-max">
              <Input id="os-max" type="number" min={1} max={1000} inputMode="numeric" value={form.max_per_order} onChange={(e) => set("max_per_order", Number(e.target.value))} />
            </Field>
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium text-navy-800">How buyers get it</legend>
            <label className="flex items-center gap-2 text-sm">
              <input suppressHydrationWarning type="checkbox" checked={form.pickup} onChange={(e) => set("pickup", e.target.checked)} className="size-4 accent-emerald-700" /> Pickup from me
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input suppressHydrationWarning type="checkbox" checked={form.delivery} onChange={(e) => set("delivery", e.target.checked)} className="size-4 accent-emerald-700" /> I deliver
            </label>
          </fieldset>
          {form.delivery && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Delivery fee (UGX)" htmlFor="os-fee" hint="Leave empty to agree with each buyer; 0 for free delivery.">
                <Input id="os-fee" inputMode="numeric" value={form.delivery_fee ?? ""} onChange={(e) => set("delivery_fee", e.target.value)} />
              </Field>
              <Field label="Where you deliver" htmlFor="os-areas">
                <Input id="os-areas" value={form.delivery_areas} maxLength={255} onChange={(e) => set("delivery_areas", e.target.value)} placeholder="e.g. Soroti City and Serere" />
              </Field>
            </div>
          )}
        </>
      )}
      {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
      <Button loading={saving} onClick={save}>Save order settings</Button>
    </Card>
  );
}
