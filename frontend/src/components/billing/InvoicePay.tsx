"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CreditCard, Printer, Smartphone } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Alert, Button, Card, Field, Input, Skeleton } from "@/components/ui";
import { cn } from "@/lib/cn";
import { ApiError, api } from "@/services/api";
import { formatMoney } from "@/utils/format";

import { receiptUrl, type Invoice, type PayMethod } from "./types";

type Instructions = { network: string; merchant_code: string; merchant_name: string; dial: string; amount: string; reference: string; steps: string[]; note: string };

/**
 * Shows an invoice and the ways to pay it. Online payments go to Pesapal; the package starts only
 * when Django confirms the payment with Pesapal, never because the browser came back.
 */
export function InvoicePay({ number }: { number: string }) {
  const qc = useQueryClient();
  const inv = useQuery({ queryKey: ["invoice", number], queryFn: () => api.get<Invoice>(`billing/invoices/${number}/`) });
  const methods = useQuery({ queryKey: ["pay-methods"], queryFn: () => api.get<PayMethod[]>("billing/payment-methods/"), staleTime: 300_000 });
  const taxInfo = useQuery({ queryKey: ["billing-info"], queryFn: () => api.get<{ company: string; tin: string; note: string }>("insights/billing-info/"), staleTime: 3_600_000 });
  const [method, setMethod] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [steps, setSteps] = useState<Instructions | null>(null);
  const [txn, setTxn] = useState("");
  const [phone, setPhone] = useState("");
  const [submitted, setSubmitted] = useState("");

  if (inv.isLoading) return <Skeleton className="h-80" />;
  if (inv.error || !inv.data) return <Alert tone="danger">This invoice could not be found.</Alert>;
  const i = inv.data;
  const chosen = method || methods.data?.[0]?.method || "";
  const selected = methods.data?.find((m) => m.method === chosen);

  async function pay() {
    setBusy("pay");
    setError("");
    try {
      const res = await api.post<{ redirect_url?: string } & Partial<Instructions>>(`billing/invoices/${number}/pay/`, { method: chosen });
      if (res.redirect_url) {
        window.location.assign(res.redirect_url); // Pesapal / Flutterwave page; they send the customer back to /billing/result
        return;
      }
      setSteps(res as Instructions);
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Payment could not be started.");
    } finally {
      setBusy("");
    }
  }

  async function submitTxn(e: React.FormEvent) {
    e.preventDefault();
    setBusy("txn");
    setError("");
    try {
      const r = await api.post<{ detail: string }>(`billing/invoices/${number}/submit-transaction/`, { method: chosen, transaction_id: txn.trim(), phone: phone.trim() });
      setSubmitted(r.detail);
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not submit.");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-sm text-muted">Invoice {i.number}</p>
            <p className="font-bold text-navy-800">{i.description}</p>
            {i.business_name && <p className="text-sm text-muted">For {i.business_name}</p>}
          </div>
          <span className={cn("rounded-full px-2.5 py-1 text-xs font-semibold", i.status === "paid" ? "bg-emerald-50 text-emerald-800" : i.status === "unpaid" ? "bg-gold-50 text-gold-800" : "bg-surface text-muted")}>{i.status_display}</span>
        </div>
        <table className="mt-4 w-full text-sm">
          <tbody>
            {i.items.map((it, n) => (
              <tr key={n} className="border-t border-line">
                <td className="py-2">{it.description}</td>
                <td className="py-2 text-right">{formatMoney(it.amount, i.currency)}</td>
              </tr>
            ))}
            {Number(i.discount) > 0 && (
              <tr className="border-t border-line text-emerald-700">
                <td className="py-2">Discount</td>
                <td className="py-2 text-right">-{formatMoney(i.discount, i.currency)}</td>
              </tr>
            )}
            <tr className="border-t-2 border-navy-800 font-extrabold text-navy-800">
              <td className="py-2">Total</td>
              <td className="py-2 text-right">{formatMoney(i.total, i.currency)}</td>
            </tr>
          </tbody>
        </table>
        {taxInfo.data && (
          <p className="mt-3 text-xs text-muted">
            {taxInfo.data.company}
            {taxInfo.data.tin ? ` · TIN ${taxInfo.data.tin}` : ""} · {taxInfo.data.note}
          </p>
        )}
      </Card>

      {i.status === "paid" ? (
        <Card className="space-y-3 p-5 text-center">
          <CheckCircle2 className="mx-auto size-10 text-emerald-700" aria-hidden="true" />
          <p className="font-bold text-navy-800">Paid. Thank you!</p>
          {i.receipt && (
            <a href={receiptUrl(i.receipt.number)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 font-semibold text-emerald-700 hover:underline">
              <Printer className="size-4" aria-hidden="true" /> Print receipt {i.receipt.number}
            </a>
          )}
          <Link href="/dashboard/billing" className="block text-sm font-semibold text-navy-800 hover:underline">Go to Plans & billing</Link>
        </Card>
      ) : i.status !== "unpaid" ? (
        <Alert>This invoice is {i.status_display.toLowerCase()} and cannot be paid.</Alert>
      ) : submitted ? (
        <Alert tone="success" title="Payment submitted">{submitted}</Alert>
      ) : steps ? (
        <Card className="space-y-3 p-5">
          <h2 className="font-bold text-navy-800">Pay with {steps.network}</h2>
          <p className="rounded-control bg-surface p-3 text-center">
            <span className="block text-xs text-muted">Merchant code</span>
            <span className="text-2xl font-extrabold tracking-wider text-navy-800">{steps.merchant_code}</span>
            <span className="block text-sm text-muted">{steps.merchant_name} · {formatMoney(steps.amount, i.currency)}</span>
          </p>
          <ol className="list-decimal space-y-1 pl-5 text-sm">
            {steps.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
          <form onSubmit={submitTxn} className="space-y-3 border-t border-line pt-3">
            <Field label="Transaction ID from the SMS" htmlFor="txn">
              <Input id="txn" value={txn} onChange={(e) => setTxn(e.target.value)} required autoComplete="off" />
            </Field>
            <Field label="Phone number you paid from" htmlFor="txn-phone">
              <Input id="txn-phone" value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" placeholder="07…" required />
            </Field>
            <Button type="submit" loading={busy === "txn"} className="w-full">I have paid - submit</Button>
          </form>
          <p className="text-xs text-muted">{steps.note}</p>
        </Card>
      ) : (
        <Card className="space-y-4 p-5">
          <h2 className="font-bold text-navy-800">How would you like to pay?</h2>
          {methods.isLoading ? (
            <Skeleton className="h-24" />
          ) : !methods.data?.length ? (
            <Alert>Online payment is not switched on yet. Please contact ESOKONI to pay.</Alert>
          ) : (
            <div role="radiogroup" className="grid gap-2">
              {methods.data.map((m) => (
                <button
                  suppressHydrationWarning
                  key={m.method}
                  type="button"
                  role="radio"
                  aria-checked={chosen === m.method}
                  onClick={() => setMethod(m.method)}
                  className={cn("flex items-center gap-3 rounded-card border-2 p-3 text-left", chosen === m.method ? "border-emerald-600 bg-emerald-50" : "border-line hover:border-navy-200")}
                >
                  {m.kind === "online" ? <CreditCard className="size-6 text-navy-800" aria-hidden="true" /> : <Smartphone className="size-6 text-navy-800" aria-hidden="true" />}
                  <span>
                    <span className="block font-semibold text-navy-800">{m.name}</span>
                    <span className="block text-xs text-muted">{m.covers || (m.instant ? "Instant" : "Confirmed by ESOKONI, usually within working hours")}</span>
                  </span>
                </button>
              ))}
            </div>
          )}
          {error && <Alert tone="danger">{error}</Alert>}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <button
              suppressHydrationWarning
              type="button"
              onClick={async () => {
                if (!window.confirm("Cancel this invoice?")) return;
                await api.post(`billing/invoices/${number}/cancel/`).catch(() => undefined);
                void qc.invalidateQueries({ queryKey: ["invoice", number] });
              }}
              className="text-sm text-muted hover:text-danger"
            >
              Cancel invoice
            </button>
            <Button onClick={() => void pay()} loading={busy === "pay"} disabled={!selected} size="lg">
              {selected?.kind === "online" ? `Pay ${formatMoney(i.total, i.currency)}` : "Show payment steps"}
            </Button>
          </div>
          <p className="text-xs text-muted">You will be taken to Pesapal's secure page for mobile money or card, then brought back here.</p>
        </Card>
      )}
    </div>
  );
}
