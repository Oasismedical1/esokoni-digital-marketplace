"use client";

import { useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import { Alert, Button, Card, Field, Input, Select, Textarea } from "@/components/ui";
import { ApiError, api } from "@/services/api";

/** "Advertise with us" request: the ESOKONI team calls back with a quote and an invoice. */
export function AdvertiseForm() {
  const [form, setForm] = useState({ company: "", contact_name: "", phone: "", email: "", placement: "homepage", months: "1", message: "" });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setFields({});
    try {
      const r = await api.post<{ detail: string }>("advertise/", { ...form, months: Number(form.months) || 1 });
      setDone(r.detail);
    } catch (err) {
      if (err instanceof ApiError) {
        setFields(err.fields);
        setError(Object.keys(err.fields).length ? "Please correct the highlighted details." : err.message);
      } else setError("Could not send. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <Card className="h-fit space-y-2 p-6 text-center">
        <Fireworks />
        <p className="text-2xl" aria-hidden="true">🎉</p>
        <p className="text-lg font-bold text-navy-800">Request received</p>
        <p className="text-muted">{done}</p>
      </Card>
    );
  }

  return (
    <Card className="h-fit p-5 lg:sticky lg:top-24">
      <h2 className="text-lg font-bold text-navy-800">Ask for a quote</h2>
      <form onSubmit={submit} className="mt-4 space-y-3">
        <Field label="Company" htmlFor="ad-co" required error={fields.company}>
          <Input id="ad-co" value={form.company} onChange={(e) => set("company", e.target.value)} required error={fields.company} />
        </Field>
        <Field label="Your name" htmlFor="ad-name" required error={fields.contact_name}>
          <Input id="ad-name" value={form.contact_name} onChange={(e) => set("contact_name", e.target.value)} autoComplete="name" required error={fields.contact_name} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Phone" htmlFor="ad-phone" required error={fields.phone}>
            <Input id="ad-phone" value={form.phone} onChange={(e) => set("phone", e.target.value)} inputMode="tel" autoComplete="tel" required error={fields.phone} />
          </Field>
          <Field label="E-mail" htmlFor="ad-email" error={fields.email}>
            <Input id="ad-email" type="email" value={form.email} onChange={(e) => set("email", e.target.value)} autoComplete="email" error={fields.email} />
          </Field>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Interested in" htmlFor="ad-place" error={fields.placement}>
            <Select id="ad-place" value={form.placement} onChange={(e) => set("placement", e.target.value)}>
              <option value="homepage">Homepage banner</option>
              <option value="category">Category banner</option>
              <option value="package">Business package</option>
              <option value="other">Other / not sure</option>
            </Select>
          </Field>
          <Field label="For how many months" htmlFor="ad-months" error={fields.months}>
            <Input id="ad-months" inputMode="numeric" value={form.months} onChange={(e) => set("months", e.target.value.replace(/\D/g, ""))} />
          </Field>
        </div>
        <Field label="Anything else" htmlFor="ad-msg" error={fields.message}>
          <Textarea id="ad-msg" value={form.message} onChange={(e) => set("message", e.target.value)} maxLength={2000} className="min-h-20" />
        </Field>
        {error && <Alert tone="danger">{error}</Alert>}
        <Button type="submit" loading={busy} className="w-full">Send request</Button>
      </form>
    </Card>
  );
}
