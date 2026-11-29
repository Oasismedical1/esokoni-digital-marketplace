"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Alert, Badge, Button, Card, Field, Input, Skeleton } from "@/components/ui";
import { ApiError, api } from "@/services/api";
import { timeAgo } from "@/utils/format";

type Enquiry = { id: number; company: string; contact_name: string; phone: string; email: string; placement: string; months: number; message: string; status: string; staff_note: string; invoice_number: string; created_at: string };
const STATUSES: [string, string][] = [["new", "New"], ["contacted", "Contacted"], ["quoted", "Quoted / invoiced"], ["won", "Won"], ["lost", "Not taken"]];
const PLACE: Record<string, string> = { homepage: "Homepage banner", category: "Category banner", package: "Business package", other: "Other" };

function InvoiceForm({ enquiry, onDone }: { enquiry?: Enquiry; onDone: () => void }) {
  const [email, setEmail] = useState(enquiry?.email ?? "");
  const [description, setDescription] = useState(enquiry ? `${PLACE[enquiry.placement] ?? "Advertising"}, ${enquiry.months} month(s) - ${enquiry.company}` : "");
  const [amount, setAmount] = useState(enquiry?.placement === "homepage" ? String(150000 * (enquiry?.months ?? 1)) : "");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const inv = await api.post<{ number: string }>("billing/admin/custom-invoice/", { email: email.trim(), description: description.trim(), amount, enquiry: enquiry?.id });
      setMsg(`Invoice ${inv.number} sent. The customer pays it from Plans & billing.`);
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not create the invoice.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit} className="mt-3 grid gap-3 rounded-card bg-surface p-4 sm:grid-cols-2">
      <Field label="Customer's ESOKONI e-mail" htmlFor={`ci-email-${enquiry?.id ?? 0}`}>
        <Input id={`ci-email-${enquiry?.id ?? 0}`} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      </Field>
      <Field label="Amount (UGX)" htmlFor={`ci-amt-${enquiry?.id ?? 0}`}>
        <Input id={`ci-amt-${enquiry?.id ?? 0}`} inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value.replace(/\D/g, ""))} required />
      </Field>
      <div className="sm:col-span-2">
        <Field label="What it is for" htmlFor={`ci-desc-${enquiry?.id ?? 0}`}>
          <Input id={`ci-desc-${enquiry?.id ?? 0}`} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={200} required />
        </Field>
      </div>
      {error && <Alert tone="danger" className="sm:col-span-2">{error}</Alert>}
      {msg && <Alert tone="success" className="sm:col-span-2">{msg}</Alert>}
      <div className="sm:col-span-2">
        <Button type="submit" loading={busy}>Create invoice</Button>
      </div>
    </form>
  );
}

/** Banner and custom advertising sales: requests from /advertise, and invoices paid through checkout. */
export default function AdvertisingSales() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["ad-enquiries"], queryFn: () => api.get<Enquiry[]>("admin/advertising-enquiries/"), retry: false });
  const [open, setOpen] = useState<number | null>(null);
  const refresh = () => void qc.invalidateQueries({ queryKey: ["ad-enquiries"] });

  if (error) return <Alert tone="danger">This page is for ESOKONI finance staff.</Alert>;
  return (
    <>
      <PageTitle title="Advertising sales" text="Requests from the Advertise with us page. Quote, invoice, then put the banner live in the admin when it is paid." />
      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !data?.length ? (
        <Card className="p-5 text-sm text-muted">No requests yet.</Card>
      ) : (
        <ul className="space-y-3">
          {data.map((e) => (
            <li key={e.id}>
              <Card className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-bold text-navy-800">{e.company}</p>
                    <p className="text-sm text-muted">{e.contact_name} · <a href={`tel:${e.phone}`} className="underline">{e.phone}</a>{e.email && <> · <a href={`mailto:${e.email}`} className="underline">{e.email}</a></>}</p>
                    <p className="text-sm">{PLACE[e.placement] ?? e.placement}, {e.months} month(s) · {timeAgo(e.created_at)}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    {e.invoice_number && <Badge tone="emerald">{e.invoice_number}</Badge>}
                    <select
                      suppressHydrationWarning
                      value={e.status}
                      aria-label={`Status of ${e.company}`}
                      onChange={async (ev) => {
                        await api.patch(`admin/advertising-enquiries/${e.id}/`, { status: ev.target.value }).catch(() => undefined);
                        refresh();
                      }}
                      className="h-9 rounded-control border border-line bg-white px-2 text-sm"
                    >
                      {STATUSES.map(([v, l]) => (
                        <option key={v} value={v}>{l}</option>
                      ))}
                    </select>
                  </div>
                </div>
                {e.message && <p className="mt-2 whitespace-pre-line text-sm text-ink">{e.message}</p>}
                <button suppressHydrationWarning type="button" onClick={() => setOpen(open === e.id ? null : e.id)} className="mt-2 text-sm font-semibold text-emerald-700 hover:underline">
                  {open === e.id ? "Close" : "Create an invoice"}
                </button>
                {open === e.id && <InvoiceForm enquiry={e} onDone={refresh} />}
              </Card>
            </li>
          ))}
        </ul>
      )}
      <Card className="mt-6 p-5">
        <h2 className="font-bold text-navy-800">Invoice without a request</h2>
        <InvoiceForm onDone={refresh} />
      </Card>
    </>
  );
}
