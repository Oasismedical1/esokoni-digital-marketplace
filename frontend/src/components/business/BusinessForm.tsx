"use client";

import { useQuery } from "@tanstack/react-query";
import { Camera } from "lucide-react";
import { useRef, useState } from "react";

import { Alert, Button, Card, Field, Input, Select, Textarea } from "@/components/ui";
import { useDistricts } from "@/hooks/useDistricts";
import { shrinkImage } from "@/lib/shrink-image";
import { ApiError, api } from "@/services/api";
import { listingsService } from "@/services/listings";

import { BUSINESS_TYPES, type Business } from "./types";

type Place = { id: number; name: string };
const KEYS = ["name", "business_type", "category", "description", "phone", "whatsapp", "email", "website", "facebook", "instagram", "tiktok", "district", "town", "physical_address", "registration_number"] as const;
type Form = Record<(typeof KEYS)[number], string>;

function toForm(b?: Business): Form {
  const f = Object.fromEntries(KEYS.map((k) => [k, ""])) as Form;
  f.business_type = "retail";
  if (!b) return f;
  for (const k of KEYS) {
    const v = (b as unknown as Record<string, unknown>)[k];
    f[k] = v === null || v === undefined ? "" : String(v);
  }
  return f;
}

/** Create a business, or edit its shop-window details, logo and banner. */
export function BusinessForm({ business, onSaved, limited }: { business?: Business; onSaved: (b: Business) => void; limited?: boolean }) {
  const { data: districts } = useDistricts();
  const { data: cats } = useQuery({ queryKey: ["category-tree"], queryFn: listingsService.categories, staleTime: 600_000 });
  const [form, setForm] = useState<Form>(toForm(business));
  const towns = useQuery({ queryKey: ["towns", form.district], enabled: Boolean(form.district), queryFn: () => api.get<Place[]>(`locations/districts/${form.district}/towns/`) });
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const logo = useRef<HTMLInputElement>(null);
  const banner = useRef<HTMLInputElement>(null);
  const set = (k: keyof Form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy("save");
    setError("");
    setDone("");
    setFields({});
    const body: Record<string, unknown> = {};
    for (const k of KEYS) {
      if (limited && ["name", "business_type", "category", "registration_number", "district", "town", "physical_address"].includes(k)) continue;
      body[k] = ["category", "district", "town"].includes(k) ? (form[k] ? Number(form[k]) : null) : form[k].trim();
    }
    try {
      const saved = business ? await api.patch<Business>(`businesses/${business.id}/`, body) : await api.post<Business>("businesses/", body);
      setDone("Saved.");
      onSaved(saved);
    } catch (err) {
      if (err instanceof ApiError) {
        setFields(err.fields);
        setError(Object.keys(err.fields).length ? "Please correct the highlighted details." : err.message);
      } else setError("Could not save. Please try again.");
    } finally {
      setBusy("");
    }
  }

  async function upload(kind: "logo" | "banner", file: File) {
    if (!business) return;
    setBusy(kind);
    setError("");
    try {
      const body = new FormData();
      body.append(kind, await shrinkImage(file, kind === "logo" ? 800 : 2000));
      const res = await fetch(`/api/backend/businesses/${business.id}/`, { method: "PATCH", body, credentials: "same-origin" });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error((data && (data[kind]?.[0] || data.detail)) || "Upload failed.");
      onSaved(data as Business);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy("");
    }
  }

  const fixed = limited ? " (owner or admin only)" : "";

  return (
    <form onSubmit={save} className="space-y-5">
      {business && (
        <Card className="space-y-3 p-5">
          <h2 className="font-bold text-navy-800">Logo and banner</h2>
          <div className="relative h-28 overflow-hidden rounded-card bg-navy-800 sm:h-36">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {business.banner && <img src={business.banner} alt="" className="size-full object-cover" />}
            <div className="absolute bottom-2 left-2 size-16 overflow-hidden rounded-control border-2 border-white bg-white">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {business.logo && <img src={business.logo} alt="" className="size-full object-cover" />}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <input suppressHydrationWarning ref={logo} type="file" accept="image/*" className="hidden" onChange={(e) => e.target.files?.[0] && void upload("logo", e.target.files[0])} />
            <input suppressHydrationWarning ref={banner} type="file" accept="image/*" className="hidden" onChange={(e) => e.target.files?.[0] && void upload("banner", e.target.files[0])} />
            <Button type="button" variant="outline" size="sm" loading={busy === "logo"} onClick={() => logo.current?.click()} icon={<Camera className="size-4" />}>{business.logo ? "Change logo" : "Add logo"}</Button>
            <Button type="button" variant="outline" size="sm" loading={busy === "banner"} onClick={() => banner.current?.click()} icon={<Camera className="size-4" />}>{business.banner ? "Change banner" : "Add banner"}</Button>
          </div>
          <p className="text-xs text-muted">Logo: square. Banner: wide (about 3 times wider than tall). Images are made smaller before upload.</p>
        </Card>
      )}

      <Card className="space-y-4 p-5">
        <h2 className="font-bold text-navy-800">The business{fixed}</h2>
        <Field label="Business name" htmlFor="b-name" required error={fields.name}>
          <Input id="b-name" value={form.name} onChange={(e) => set("name", e.target.value)} maxLength={200} disabled={limited} error={fields.name} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Type of business" htmlFor="b-type" error={fields.business_type}>
            <Select id="b-type" value={form.business_type} onChange={(e) => set("business_type", e.target.value)} disabled={limited}>
              {BUSINESS_TYPES.map(([v, l]) => (
                <option key={v} value={v}>{l}</option>
              ))}
            </Select>
          </Field>
          <Field label="Main category" htmlFor="b-cat" error={fields.category}>
            <Select id="b-cat" value={form.category} onChange={(e) => set("category", e.target.value)} disabled={limited}>
              <option value="">Choose…</option>
              {cats?.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label="Registration number (optional)" htmlFor="b-reg" hint="From URSB. Helps verification; never shown publicly." error={fields.registration_number}>
          <Input id="b-reg" value={form.registration_number} onChange={(e) => set("registration_number", e.target.value)} disabled={limited} />
        </Field>
        <Field label="About the business" htmlFor="b-desc" hint="What you sell or do, brands, opening hours, delivery." error={fields.description}>
          <Textarea id="b-desc" value={form.description} onChange={(e) => set("description", e.target.value)} maxLength={3000} />
        </Field>
      </Card>

      <Card className="space-y-4 p-5">
        <h2 className="font-bold text-navy-800">Where to find you</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="District" htmlFor="b-district" error={fields.district}>
            <Select id="b-district" value={form.district} onChange={(e) => setForm((f) => ({ ...f, district: e.target.value, town: "" }))} disabled={limited}>
              <option value="">Choose…</option>
              {districts?.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </Select>
          </Field>
          <Field label="Town" htmlFor="b-town" error={fields.town}>
            <Select id="b-town" value={form.town} onChange={(e) => set("town", e.target.value)} disabled={limited || !towns.data?.length}>
              <option value="">{towns.data?.length ? "Choose…" : "-"}</option>
              {towns.data?.map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
            </Select>
          </Field>
        </div>
        <Field label="Street address or landmark" htmlFor="b-addr" error={fields.physical_address}>
          <Input id="b-addr" value={form.physical_address} onChange={(e) => set("physical_address", e.target.value)} maxLength={255} disabled={limited} />
        </Field>
      </Card>

      <Card className="space-y-4 p-5">
        <h2 className="font-bold text-navy-800">Contacts (shown on your storefront)</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Phone" htmlFor="b-phone" error={fields.phone}>
            <Input id="b-phone" value={form.phone} onChange={(e) => set("phone", e.target.value)} inputMode="tel" />
          </Field>
          <Field label="WhatsApp" htmlFor="b-wa" error={fields.whatsapp}>
            <Input id="b-wa" value={form.whatsapp} onChange={(e) => set("whatsapp", e.target.value)} inputMode="tel" />
          </Field>
          <Field label="E-mail" htmlFor="b-email" error={fields.email}>
            <Input id="b-email" type="email" value={form.email} onChange={(e) => set("email", e.target.value)} />
          </Field>
          <Field label="Website" htmlFor="b-web" error={fields.website}>
            <Input id="b-web" value={form.website} onChange={(e) => set("website", e.target.value)} placeholder="https://" inputMode="url" />
          </Field>
          <Field label="Facebook page" htmlFor="b-fb" error={fields.facebook}>
            <Input id="b-fb" value={form.facebook} onChange={(e) => set("facebook", e.target.value)} placeholder="https://facebook.com/…" />
          </Field>
          <Field label="Instagram" htmlFor="b-ig" error={fields.instagram}>
            <Input id="b-ig" value={form.instagram} onChange={(e) => set("instagram", e.target.value)} placeholder="https://instagram.com/…" />
          </Field>
          <Field label="TikTok" htmlFor="b-tt" error={fields.tiktok}>
            <Input id="b-tt" value={form.tiktok} onChange={(e) => set("tiktok", e.target.value)} placeholder="https://tiktok.com/@…" />
          </Field>
        </div>
      </Card>

      {error && <Alert tone="danger">{error}</Alert>}
      {done && <Alert tone="success">{done}</Alert>}
      <Button type="submit" size="lg" loading={busy === "save"}>{business ? "Save changes" : "Create business"}</Button>
    </form>
  );
}
