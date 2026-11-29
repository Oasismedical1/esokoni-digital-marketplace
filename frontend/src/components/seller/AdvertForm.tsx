"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, ExternalLink, PartyPopper } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import { useSummary } from "@/components/dashboard/hooks";
import { Alert, Button, Card, Field, Input, Select, Textarea } from "@/components/ui";
import { useDistricts } from "@/hooks/useDistricts";
import { cn } from "@/lib/cn";
import { CURRENCY } from "@/lib/config";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";
import type { ListingPhoto } from "@/types/api";
import { formatMoney } from "@/utils/format";

import { CategoryPicker } from "./CategoryPicker";
import { DetailField } from "./DetailField";
import { PhotoManager } from "./PhotoManager";
import { ADVERTISER_ROLES, CONDITIONS, LISTING_TYPES, PRICE_TYPES, type CategorySchema, type OwnerListing } from "./types";

type Place = { id: number; name: string };
type Form = {
  title: string;
  listing_type: string;
  condition: string;
  description: string;
  quantity: string;
  price_type: string;
  price: string;
  district: string;
  town: string;
  locality: string;
  location_text: string;
  business: string;
  advertiser_role: string;
  authorisation_note: string;
  attributes: Record<string, string | string[]>;
};

const STEPS = ["Category", "Details", "Price & place", "Photos", "Check & publish"];
const STEP_OF: Record<string, number> = {
  category: 0, title: 1, listing_type: 1, condition: 1, description: 1, quantity: 1, attributes: 1,
  price: 2, price_type: 2, district: 2, town: 2, locality: 2, location_text: 2, business: 2, advertiser_role: 2, authorisation_note: 2,
};
const blank: Form = {
  title: "", listing_type: "sale", condition: "not_applicable", description: "", quantity: "1", price_type: "negotiable", price: "",
  district: "", town: "", locality: "", location_text: "", business: "", advertiser_role: "owner", authorisation_note: "", attributes: {},
};

function fromListing(l: OwnerListing): Form {
  return {
    title: l.title, listing_type: l.listing_type, condition: l.condition, description: l.description, quantity: String(l.quantity ?? 1),
    price_type: l.price_type, price: l.price ? String(Math.round(Number(l.price))) : "", district: l.district ? String(l.district) : "",
    town: l.town ? String(l.town) : "", locality: l.locality ? String(l.locality) : "", location_text: l.location_text || "",
    business: l.business ? String(l.business.id) : "", advertiser_role: l.advertiser_role || "owner", authorisation_note: l.authorisation_note || "",
    attributes: { ...l.attributes },
  };
}

/** Post a new advert in five short steps, or edit an existing one (same screens). */
export function AdvertForm({ existing }: { existing?: OwnerListing }) {
  const qc = useQueryClient();
  const { data: districts } = useDistricts();
  const { data: summary } = useSummary();
  const [step, setStep] = useState(existing ? 1 : 0);
  const [slug, setSlug] = useState(existing?.category.slug ?? "");
  const [form, setForm] = useState<Form>(existing ? fromListing(existing) : blank);
  const [listing, setListing] = useState<OwnerListing | null>(existing ?? null);
  const [photos, setPhotos] = useState<ListingPhoto[]>(existing?.photos ?? []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [done, setDone] = useState<OwnerListing | null>(null);
  const [video, setVideo] = useState("");
  const [videoMsg, setVideoMsg] = useState("");

  const schema = useQuery({ queryKey: ["category-schema", slug], enabled: Boolean(slug), queryFn: () => api.get<CategorySchema>(`categories/${slug}/`) });
  const towns = useQuery({ queryKey: ["towns", form.district], enabled: Boolean(form.district), queryFn: () => api.get<Place[]>(`locations/districts/${form.district}/towns/`) });
  const localities = useQuery({ queryKey: ["localities", form.town], enabled: Boolean(form.town), queryFn: () => api.get<Place[]>(`locations/towns/${form.town}/localities/`) });
  const cat = schema.data;
  const types = useMemo(() => (cat?.allowed_listing_types?.length ? LISTING_TYPES.filter(([v]) => cat.allowed_listing_types.includes(v)) : LISTING_TYPES), [cat]);
  const businesses = (summary?.businesses ?? []).filter((b) => !["suspended", "rejected"].includes(b.status));
  const set = <K extends keyof Form>(k: K, v: Form[K]) => setForm((f) => ({ ...f, [k]: v }));
  const editingLive = existing && !["draft", "rejected"].includes(existing.status);

  useEffect(() => {
    if (types.length && !types.some(([v]) => v === form.listing_type)) set("listing_type", types[0][0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [types]);

  function payload() {
    const priced = ["fixed", "negotiable"].includes(form.price_type);
    return {
      category: cat?.id,
      title: form.title.trim(),
      listing_type: form.listing_type,
      condition: form.condition,
      description: form.description.trim(),
      quantity: Math.max(1, Number(form.quantity) || 1),
      price_type: form.price_type,
      price: priced ? form.price.replace(/[^\d.]/g, "") || null : null,
      currency: CURRENCY,
      district: form.district ? Number(form.district) : null,
      town: form.town ? Number(form.town) : null,
      locality: form.locality ? Number(form.locality) : null,
      location_text: form.location_text.trim(),
      business: form.business ? Number(form.business) : null,
      advertiser_role: form.advertiser_role,
      authorisation_note: form.advertiser_role === "agent" ? form.authorisation_note.trim() : "",
      attributes: form.attributes,
    };
  }

  function showErrors(err: unknown) {
    if (err instanceof ApiError) {
      const f = { ...err.fields };
      const attrs = (err.body as Record<string, unknown> | null)?.attributes;
      if (attrs && typeof attrs === "object") for (const [k, v] of Object.entries(attrs)) f[`attr_${k}`] = String(Array.isArray(v) ? v[0] : v);
      setFields(f);
      const first = Object.keys(err.fields).map((k) => STEP_OF[k]).filter((n) => n !== undefined).sort()[0];
      if (first !== undefined && first < step) setStep(first);
      setError(Object.keys(f).length ? "Please correct the highlighted details." : err.message);
    } else setError("Something went wrong. Please try again.");
  }

  function checkStep(n: number): boolean {
    const f: Record<string, string> = {};
    if (n === 1) {
      if (form.title.trim().length < 5) f.title = "Write a title of at least 5 characters.";
      if (form.description.trim().length < 20) f.description = "Describe it in at least 20 characters.";
      for (const d of cat?.fields_schema ?? []) {
        const v = form.attributes[d.key];
        if (d.is_required && (!v || (Array.isArray(v) && !v.length))) f[`attr_${d.key}`] = `${d.label} is required.`;
      }
    }
    if (n === 2) {
      if (["fixed", "negotiable"].includes(form.price_type) && !form.price) f.price = "Enter the price, or choose another price option.";
      if (!form.district) f.district = "Choose the district.";
    }
    setFields(f);
    setError(Object.keys(f).length ? "Please fill in the highlighted details." : "");
    return !Object.keys(f).length;
  }

  async function save(): Promise<OwnerListing | null> {
    setBusy(true);
    setError("");
    try {
      const saved = listing
        ? await api.patch<OwnerListing>(`my/listings/${listing.public_reference}/`, payload())
        : await api.post<OwnerListing>("my/listings/", payload());
      setListing(saved);
      if (!existing) window.history.replaceState(null, "", `/dashboard/seller/adverts/${saved.public_reference}/edit`);
      void qc.invalidateQueries({ queryKey: ["my-listings"] });
      return saved;
    } catch (err) {
      showErrors(err);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function next() {
    if (!checkStep(step)) return;
    if (step === 2 && !(await save())) return;
    setStep((s) => Math.min(4, s + 1));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function publish() {
    if (!listing) return;
    setBusy(true);
    setError("");
    try {
      const saved = await save();
      if (!saved) return;
      const result = editingLive ? saved : await api.post<OwnerListing>(`my/listings/${saved.public_reference}/submit/`);
      void qc.invalidateQueries({ queryKey: ["my-listings"] });
      void qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setDone(result);
    } catch (err) {
      showErrors(err);
    } finally {
      setBusy(false);
    }
  }

  async function addVideo() {
    if (!listing || !video.trim()) return;
    setVideoMsg("");
    try {
      await api.post(`my/listings/${listing.public_reference}/videos/`, { url: video.trim() });
      setVideo("");
      setVideoMsg("Video added. It shows on the advert after a quick check.");
    } catch (err) {
      setVideoMsg(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not add the video.");
    }
  }

  if (done) {
    const live = done.status === "published";
    return (
      <Card className="mx-auto max-w-xl space-y-4 p-8 text-center">
        <Fireworks />
        <span className="mx-auto grid size-16 place-items-center rounded-full bg-emerald-700 text-white">
          <PartyPopper className="size-8" aria-hidden="true" />
        </span>
        <h2 className="text-2xl font-extrabold text-navy-800">{editingLive ? "Changes saved" : live ? "Your advert is live! 🎉" : "Thank you! Your advert is with us 🎉"}</h2>
        <p className="text-muted">
          {live
            ? "Buyers can find it now. Enquiries arrive in your ESOKONI messages and notifications."
            : "Our team checks new adverts to keep ESOKONI safe - usually within a few hours. We will notify you when it goes live."}
        </p>
        <div className="grid gap-2 sm:grid-cols-2">
          {live && (
            <Link href={routes.listing(done.public_reference, done.title)} className="flex h-11 items-center justify-center gap-2 rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
              <ExternalLink className="size-4" aria-hidden="true" /> View advert
            </Link>
          )}
          <Link href="/dashboard/seller/adverts" className="flex h-11 items-center justify-center rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50">
            My adverts
          </Link>
          {!editingLive && (
            <a href="/post-advertisement" className="flex h-11 items-center justify-center rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50 sm:col-span-2">
              Post another advert
            </a>
          )}
        </div>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-3xl">
      <ol className="mb-6 flex items-center gap-1 overflow-x-auto text-xs font-semibold sm:text-sm">
        {STEPS.map((label, i) => (
          <li key={label} className="flex shrink-0 items-center gap-1">
            <button
              suppressHydrationWarning
              type="button"
              disabled={i > step || (i === 0 && Boolean(existing))}
              onClick={() => setStep(i)}
              className={cn("flex items-center gap-1.5 rounded-full px-2.5 py-1.5", i === step ? "bg-navy-800 text-white" : i < step ? "text-emerald-700 hover:bg-emerald-50" : "text-muted")}
            >
              <span className={cn("grid size-5 place-items-center rounded-full text-[11px]", i < step ? "bg-emerald-700 text-white" : i === step ? "bg-white text-navy-800" : "bg-surface")}>
                {i < step ? <Check className="size-3" /> : i + 1}
              </span>
              {label}
            </button>
            {i < STEPS.length - 1 && <span className="h-px w-3 bg-line sm:w-5" aria-hidden="true" />}
          </li>
        ))}
      </ol>

      {step === 0 && (
        <Card className="p-5 sm:p-6">
          <h2 className="mb-4 text-lg font-bold text-navy-800">What are you advertising?</h2>
          <CategoryPicker
            onPick={(s) => {
              setSlug(s);
              setForm((f) => ({ ...f, attributes: {} }));
              setStep(1);
            }}
          />
        </Card>
      )}

      {step > 0 && cat?.is_prohibited && <Alert tone="danger">Adverts in {cat.name} are not accepted on ESOKONI.</Alert>}

      {step === 1 && cat && (
        <Card className="space-y-4 p-5 sm:p-6">
          <p className="text-sm text-muted">
            Category: <span className="font-semibold text-navy-800">{[...cat.breadcrumb.map((b) => b.name)].join(" › ") || cat.name}</span>
            {!existing && (
              <button suppressHydrationWarning type="button" onClick={() => setStep(0)} className="ml-2 font-semibold text-emerald-700 hover:underline">change</button>
            )}
          </p>
          <Field label="Title" htmlFor="ad-title" required error={fields.title} hint="Say exactly what it is, e.g. Toyota Premio 2012, automatic, Soroti">
            <Input id="ad-title" value={form.title} onChange={(e) => set("title", e.target.value)} maxLength={120} error={fields.title} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Advert type" htmlFor="ad-type" error={fields.listing_type}>
              <Select id="ad-type" value={form.listing_type} onChange={(e) => set("listing_type", e.target.value)}>
                {types.map(([v, l]) => (
                  <option key={v} value={v}>{l}</option>
                ))}
              </Select>
            </Field>
            <Field label="Condition" htmlFor="ad-cond" error={fields.condition}>
              <Select id="ad-cond" value={form.condition} onChange={(e) => set("condition", e.target.value)}>
                {CONDITIONS.map(([v, l]) => (
                  <option key={v} value={v}>{l}</option>
                ))}
              </Select>
            </Field>
            <Field label="Quantity" htmlFor="ad-qty" error={fields.quantity}>
              <Input id="ad-qty" inputMode="numeric" value={form.quantity} onChange={(e) => set("quantity", e.target.value.replace(/\D/g, ""))} />
            </Field>
          </div>
          {cat.fields_schema.length > 0 && (
            <div className="grid gap-4 rounded-card bg-surface p-4 sm:grid-cols-2">
              {cat.fields_schema.map((d) => (
                <DetailField key={d.key} f={d} value={form.attributes[d.key] ?? ""} error={fields[`attr_${d.key}`]} onChange={(v) => set("attributes", { ...form.attributes, [d.key]: v })} />
              ))}
            </div>
          )}
          <Field label="Description" htmlFor="ad-desc" required error={fields.description} hint={`${form.description.trim().length} characters. Include condition, features, and why you are selling.`}>
            <Textarea id="ad-desc" value={form.description} onChange={(e) => set("description", e.target.value)} maxLength={5000} className="min-h-40" error={fields.description} />
          </Field>
        </Card>
      )}

      {step === 2 && (
        <Card className="space-y-4 p-5 sm:p-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Price" htmlFor="ad-ptype" error={fields.price_type}>
              <Select id="ad-ptype" value={form.price_type} onChange={(e) => set("price_type", e.target.value)}>
                {PRICE_TYPES.map(([v, l]) => (
                  <option key={v} value={v}>{l}</option>
                ))}
              </Select>
            </Field>
            {["fixed", "negotiable"].includes(form.price_type) && (
              <Field label={`Amount (${CURRENCY})`} htmlFor="ad-price" required error={fields.price} hint={form.price ? formatMoney(form.price) : undefined}>
                <Input id="ad-price" inputMode="numeric" value={form.price} onChange={(e) => set("price", e.target.value.replace(/\D/g, ""))} placeholder="e.g. 2500000" error={fields.price} />
              </Field>
            )}
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="District" htmlFor="ad-district" required error={fields.district}>
              <Select id="ad-district" value={form.district} onChange={(e) => setForm((f) => ({ ...f, district: e.target.value, town: "", locality: "" }))} error={fields.district}>
                <option value="">Choose…</option>
                {districts?.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            </Field>
            <Field label="Town" htmlFor="ad-town" error={fields.town}>
              <Select id="ad-town" value={form.town} disabled={!towns.data?.length} onChange={(e) => setForm((f) => ({ ...f, town: e.target.value, locality: "" }))}>
                <option value="">{towns.data?.length ? "Choose…" : "-"}</option>
                {towns.data?.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </Select>
            </Field>
            <Field label="Area" htmlFor="ad-loc" error={fields.locality}>
              <Select id="ad-loc" value={form.locality} disabled={!localities.data?.length} onChange={(e) => set("locality", e.target.value)}>
                <option value="">{localities.data?.length ? "Choose…" : "-"}</option>
                {localities.data?.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </Select>
            </Field>
          </div>
          <Field label="Landmark or directions (optional)" htmlFor="ad-where" hint="E.g. near Soroti main market. Do not write your home address." error={fields.location_text}>
            <Input id="ad-where" value={form.location_text} onChange={(e) => set("location_text", e.target.value)} maxLength={200} />
          </Field>
          <div className="grid gap-4 border-t border-line pt-4 sm:grid-cols-2">
            {businesses.length > 0 && (
              <Field label="Post as" htmlFor="ad-biz" error={fields.business}>
                <Select id="ad-biz" value={form.business} onChange={(e) => set("business", e.target.value)}>
                  <option value="">Myself</option>
                  {businesses.map((b) => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </Select>
              </Field>
            )}
            <Field label="You are" htmlFor="ad-role" error={fields.advertiser_role}>
              <Select id="ad-role" value={form.advertiser_role} onChange={(e) => set("advertiser_role", e.target.value)}>
                {ADVERTISER_ROLES.map(([v, l]) => (
                  <option key={v} value={v}>{l}</option>
                ))}
              </Select>
            </Field>
          </div>
          {form.advertiser_role === "agent" && (
            <Field label="How the owner authorised you (private)" htmlFor="ad-auth" hint="E.g. signed mandate letter dated 10 Nov 2026. Only ESOKONI staff see this." error={fields.authorisation_note}>
              <Input id="ad-auth" value={form.authorisation_note} onChange={(e) => set("authorisation_note", e.target.value)} maxLength={255} />
            </Field>
          )}
        </Card>
      )}

      {step === 3 && listing && (
        <Card className="space-y-5 p-5 sm:p-6">
          <div>
            <h2 className="text-lg font-bold text-navy-800">Photos</h2>
            <p className="text-sm text-muted">At least one photo is needed. Adverts with 4 or more clear photos get many more enquiries.</p>
          </div>
          <PhotoManager reference={listing.public_reference} photos={photos} onChange={setPhotos} />
          <div className="border-t border-line pt-4">
            <Field label="YouTube or Vimeo video (optional)" htmlFor="ad-video" hint="Paste the link to a short walk-around video.">
              <div className="flex gap-2">
                <Input id="ad-video" value={video} onChange={(e) => setVideo(e.target.value)} placeholder="https://youtu.be/…" inputMode="url" />
                <Button type="button" variant="outline" onClick={() => void addVideo()} disabled={!video.trim()}>Add</Button>
              </div>
            </Field>
            {videoMsg && <p className="mt-2 text-sm text-navy-800">{videoMsg}</p>}
          </div>
        </Card>
      )}

      {step === 4 && listing && (
        <Card className="space-y-4 p-5 sm:p-6">
          <h2 className="text-lg font-bold text-navy-800">Check your advert</h2>
          {existing?.status === "rejected" && existing.review_notes && (
            <Alert tone="warning" title="Why it was not approved">{existing.review_notes}</Alert>
          )}
          <div className="flex gap-4">
            {photos[0] && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={(photos.find((p) => p.is_primary) ?? photos[0]).thumbnail || photos[0].image} alt="" className="size-24 shrink-0 rounded-card object-cover" />
            )}
            <div className="min-w-0">
              <p className="font-bold text-navy-800">{form.title}</p>
              <p className="font-extrabold text-emerald-700">{["fixed", "negotiable"].includes(form.price_type) ? formatMoney(form.price) : PRICE_TYPES.find(([v]) => v === form.price_type)?.[1]}</p>
              <p className="text-sm text-muted">{cat?.name} · {districts?.find((d) => String(d.id) === form.district)?.name} · {photos.length} photo{photos.length === 1 ? "" : "s"}</p>
            </div>
          </div>
          <p className="line-clamp-4 whitespace-pre-line text-sm text-ink">{form.description}</p>
          {!photos.length && <Alert tone="warning">Add at least one photo before publishing.</Alert>}
          <p className="text-xs text-muted">
            By publishing you confirm the advert is true, the item is yours to sell (or you are authorised), and it follows the{" "}
            <Link href="/policies/terms" target="_blank" className="underline">Terms</Link>.
          </p>
        </Card>
      )}

      {error && <Alert tone="danger" className="mt-4">{error}</Alert>}

      {step > 0 && (
        <div className="mt-5 flex items-center justify-between gap-3">
          <Button type="button" variant="ghost" onClick={() => setStep((s) => Math.max(existing ? 1 : 0, s - 1))} icon={<ArrowLeft className="size-4" />} disabled={busy || (existing && step === 1)}>
            Back
          </Button>
          {step < 4 ? (
            <Button type="button" onClick={() => void next()} loading={busy} disabled={!cat || cat.is_prohibited}>
              {step === 2 ? (listing ? "Save and continue" : "Save draft and add photos") : "Continue"}
              <ArrowRight className="size-4" aria-hidden="true" />
            </Button>
          ) : (
            <Button type="button" size="lg" onClick={() => void publish()} loading={busy} disabled={!photos.length}>
              {editingLive ? "Save changes" : existing?.status === "rejected" ? "Send for review again" : "Publish advert"}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
