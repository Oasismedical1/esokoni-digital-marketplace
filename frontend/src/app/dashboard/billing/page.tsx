"use client";

import { useQuery } from "@tanstack/react-query";
import { Printer, Sparkles } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { receiptUrl, type Invoice, type MyPackage } from "@/components/billing/types";
import type { Business } from "@/components/business/types";
import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Badge, ButtonLink, Card, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import { formatMoney } from "@/utils/format";

type Promo = { id: number; type: { name: string }; status: string; listing_reference: string | null; business_name: string | null; starts_at: string | null; ends_at: string | null };
const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("en-UG", { day: "numeric", month: "short", year: "numeric" }) : "-");

export default function BillingPage() {
  const { user } = useSession();
  const [account, setAccount] = useState("");
  const mine = useQuery({ queryKey: ["my-businesses", user?.id], enabled: Boolean(user), queryFn: () => api.get<Business[]>("businesses/my/") });
  const accounts = ((mine.data ?? []) as Business[]).filter((b) => ["owner", "admin"].includes(b.my_role ?? "owner"));
  const pkg = useQuery({ queryKey: ["my-package", account], enabled: Boolean(user), queryFn: () => api.get<MyPackage>("billing/subscription/", { business: account || undefined }) });
  const invoices = useQuery({ queryKey: ["invoices", user?.id], enabled: Boolean(user), queryFn: () => api.get<Invoice[]>("billing/invoices/") });
  const promos = useQuery({ queryKey: ["promotions", user?.id], enabled: Boolean(user), queryFn: () => api.get<Promo[]>("billing/promotions/") });
  const p = pkg.data;

  return (
    <>
      <PageTitle title="Plans & billing" text="Your package, payments and promotions. Payments are for ESOKONI advertising only." />
      {accounts.length > 0 && (
        <label className="mb-4 flex items-center gap-2 text-sm">
          <span className="text-muted">Account</span>
          <select suppressHydrationWarning value={account} onChange={(e) => setAccount(e.target.value)} className="h-9 rounded-control border border-line bg-white px-2">
            <option value="">Personal</option>
            {accounts.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
        </label>
      )}

      {pkg.isLoading || !p ? (
        <Skeleton className="h-40" />
      ) : (
        <Card className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-sm text-muted">Current package</p>
              <p className="text-xl font-extrabold text-navy-800">{p.plan?.name ?? "Free"}</p>
              {p.subscription?.ends_at && <p className="text-sm text-muted">Runs until {date(p.subscription.ends_at)}, then returns to the free package unless renewed.</p>}
            </div>
            <ButtonLink href={`/pricing${account ? `?for=business&business=${account}` : ""}`} variant="outline">{p.on_free_plan ? "See packages" : "Renew or change"}</ButtonLink>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
            <div className="rounded-control bg-surface p-3">
              <dt className="text-muted">Live adverts</dt>
              <dd className="text-lg font-bold text-navy-800">{p.active_listings}{p.listing_limit !== null ? ` / ${p.listing_limit}` : ""}</dd>
            </div>
            <div className="rounded-control bg-surface p-3">
              <dt className="text-muted">Featured credits</dt>
              <dd className="text-lg font-bold text-navy-800">{p.featured_credits}</dd>
            </div>
            {p.listings_left !== null && (
              <div className="rounded-control bg-surface p-3">
                <dt className="text-muted">Adverts left</dt>
                <dd className="text-lg font-bold text-navy-800">{p.listings_left}</dd>
              </div>
            )}
          </dl>
          {p.pending_invoice && (
            <p className="mt-3 text-sm">
              An unpaid invoice is waiting: <Link href={`/billing/checkout?invoice=${p.pending_invoice}`} className="font-semibold text-emerald-700 underline">pay {p.pending_invoice}</Link>
            </p>
          )}
        </Card>
      )}

      <section className="mt-6">
        <h2 className="mb-3 text-lg font-bold text-navy-800">Invoices and receipts</h2>
        {invoices.isLoading ? (
          <Skeleton className="h-24" />
        ) : !invoices.data?.length ? (
          <p className="text-sm text-muted">No invoices yet.</p>
        ) : (
          <Card className="overflow-x-auto">
            <table className="w-full min-w-[32rem] text-sm">
              <thead>
                <tr className="border-b border-line bg-surface text-left">
                  <th className="px-4 py-2.5">Invoice</th>
                  <th className="px-4 py-2.5">For</th>
                  <th className="px-4 py-2.5 text-right">Amount</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5" />
                </tr>
              </thead>
              <tbody>
                {invoices.data.map((i) => (
                  <tr key={i.number} className="border-b border-line last:border-0">
                    <td className="px-4 py-2.5">
                      <span className="font-semibold text-navy-800">{i.number}</span>
                      <span className="block text-xs text-muted">{date(i.issued_at)}</span>
                    </td>
                    <td className="px-4 py-2.5">{i.description}{i.business_name ? ` (${i.business_name})` : ""}</td>
                    <td className="px-4 py-2.5 text-right font-semibold">{formatMoney(i.total, i.currency)}</td>
                    <td className="px-4 py-2.5">
                      <Badge tone={i.status === "paid" ? "emerald" : i.status === "unpaid" ? "gold" : "neutral"}>{i.status_display}</Badge>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {i.status === "unpaid" && <Link href={`/billing/checkout?invoice=${i.number}`} className="font-semibold text-emerald-700 hover:underline">Pay</Link>}
                      {i.receipt && (
                        <a href={receiptUrl(i.receipt.number)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold text-navy-800 hover:underline">
                          <Printer className="size-3.5" aria-hidden="true" /> Receipt
                        </a>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
      </section>

      <section className="mt-6">
        <h2 className="mb-3 flex items-center gap-2 text-lg font-bold text-navy-800">
          <Sparkles className="size-5 text-gold-600" aria-hidden="true" /> Promotions
        </h2>
        {!promos.data?.length ? (
          <p className="text-sm text-muted">No promotions yet. Use the Promote button on a live advert in My adverts.</p>
        ) : (
          <ul className="space-y-2">
            {promos.data.map((pr) => (
              <li key={pr.id} className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-line bg-white p-3 text-sm">
                <span>
                  <span className="font-semibold text-navy-800">{pr.type.name}</span>
                  <span className="text-muted"> · {pr.listing_reference ?? pr.business_name}</span>
                </span>
                <span className="text-muted">{pr.status === "active" ? `until ${date(pr.ends_at)}` : pr.status}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
