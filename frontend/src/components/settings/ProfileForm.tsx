"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Alert, Button, Card, Field, Input, Select, Skeleton, Textarea } from "@/components/ui";
import { useDistricts } from "@/hooks/useDistricts";
import { useSession } from "@/hooks/useSession";
import { ApiError, api } from "@/services/api";

type Profile = {
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string;
  whatsapp_number: string;
  preferred_contact: string;
  display_name: string;
  bio: string;
  avatar: string | null;
  location_district: number | null;
  phone_verified: boolean;
};

const CONTACT = [
  ["phone_whatsapp", "Phone calls and WhatsApp"],
  ["phone", "Phone calls only"],
  ["whatsapp", "WhatsApp only"],
  ["in_app", "ESOKONI messages only (number hidden)"],
];

export function ProfileForm() {
  const { user, reload } = useSession();
  const qc = useQueryClient();
  const { data: districts } = useDistricts();
  const { data, isLoading } = useQuery({ queryKey: ["me", user?.id], enabled: Boolean(user), queryFn: () => api.get<Profile>("buyers/me/") });
  const [form, setForm] = useState<Profile | null>(null);
  const [busy, setBusy] = useState(false);
  const [photoBusy, setPhotoBusy] = useState(false);
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const file = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (data) setForm(data);
  }, [data]);

  if (isLoading || !form) return <Skeleton className="h-96" />;
  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setForm((f) => (f ? { ...f, [k]: v } : f));

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    setBusy(true);
    setDone("");
    setError("");
    setFields({});
    try {
      const { first_name, last_name, display_name, phone_number, whatsapp_number, preferred_contact, bio, location_district } = form;
      const fresh = await api.patch<Profile>("buyers/me/", { first_name, last_name, display_name, phone_number, whatsapp_number, preferred_contact, bio, location_district });
      qc.setQueryData(["me", user?.id], fresh);
      void qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      await reload();
      setDone("Your profile is saved.");
    } catch (err) {
      if (err instanceof ApiError) {
        setFields(err.fields);
        setError(Object.keys(err.fields).length ? "Please correct the highlighted details." : err.message);
      } else setError("Could not save. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function upload(f: File) {
    setPhotoBusy(true);
    setError("");
    try {
      const body = new FormData();
      body.append("avatar", f);
      await api.upload("sellers/me/avatar/", body);
      await qc.invalidateQueries({ queryKey: ["me"] });
    } catch (err) {
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not upload the photo.");
    } finally {
      setPhotoBusy(false);
    }
  }

  const initial = (form.display_name || form.first_name || form.email).charAt(0).toUpperCase();

  return (
    <form onSubmit={save} className="space-y-5">
      <Card className="flex flex-wrap items-center gap-4 p-5">
        {form.avatar ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={form.avatar} alt="Your profile photo" className="size-20 rounded-full object-cover ring-2 ring-line" />
        ) : (
          <span className="grid size-20 place-items-center rounded-full bg-navy-800 text-3xl font-bold text-white">{initial}</span>
        )}
        <div className="space-y-2">
          <p className="text-sm text-muted">A clear photo of you or your logo builds trust. JPG or PNG; we remove hidden location data.</p>
          <div className="flex gap-2">
            <input suppressHydrationWarning ref={file} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
            <Button type="button" variant="outline" size="sm" loading={photoBusy} onClick={() => file.current?.click()} icon={<Camera className="size-4" />}>
              {form.avatar ? "Change photo" : "Add photo"}
            </Button>
            {form.avatar && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                icon={<Trash2 className="size-4" />}
                onClick={async () => {
                  await api.delete("sellers/me/avatar/").catch(() => undefined);
                  void qc.invalidateQueries({ queryKey: ["me"] });
                }}
              >
                Remove
              </Button>
            )}
          </div>
        </div>
      </Card>

      <Card className="space-y-4 p-5">
        <h2 className="font-bold text-navy-800">About you</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="First name" htmlFor="p-first" error={fields.first_name}>
            <Input id="p-first" value={form.first_name} onChange={(e) => set("first_name", e.target.value)} autoComplete="given-name" error={fields.first_name} />
          </Field>
          <Field label="Last name" htmlFor="p-last" error={fields.last_name}>
            <Input id="p-last" value={form.last_name} onChange={(e) => set("last_name", e.target.value)} autoComplete="family-name" error={fields.last_name} />
          </Field>
        </div>
        <Field label="Name shown on your adverts" htmlFor="p-display" hint="Leave empty to use your full name." error={fields.display_name}>
          <Input id="p-display" value={form.display_name} onChange={(e) => set("display_name", e.target.value)} maxLength={160} error={fields.display_name} />
        </Field>
        <Field label="Your district" htmlFor="p-district" error={fields.location_district}>
          <Select id="p-district" value={form.location_district ?? ""} onChange={(e) => set("location_district", e.target.value ? Number(e.target.value) : null)}>
            <option value="">Choose a district</option>
            {districts?.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </Select>
        </Field>
        <Field label="Short description" htmlFor="p-bio" hint="What you buy or sell, your experience, opening hours." error={fields.bio}>
          <Textarea id="p-bio" value={form.bio} onChange={(e) => set("bio", e.target.value)} maxLength={1000} />
        </Field>
      </Card>

      <Card className="space-y-4 p-5">
        <h2 className="font-bold text-navy-800">How buyers can reach you</h2>
        <Field label="Phone number" htmlFor="p-phone" error={fields.phone_number} hint={form.phone_verified ? "Verified. Changing it means verifying the new number." : "Not verified yet."}>
          <Input id="p-phone" value={form.phone_number} onChange={(e) => set("phone_number", e.target.value)} inputMode="tel" autoComplete="tel" error={fields.phone_number} />
        </Field>
        <Field label="WhatsApp number" htmlFor="p-wa" hint="Leave empty if it is the same as your phone." error={fields.whatsapp_number}>
          <Input id="p-wa" value={form.whatsapp_number} onChange={(e) => set("whatsapp_number", e.target.value)} inputMode="tel" error={fields.whatsapp_number} />
        </Field>
        <Field label="Signed-in buyers may contact me by" htmlFor="p-contact" error={fields.preferred_contact}>
          <Select id="p-contact" value={form.preferred_contact} onChange={(e) => set("preferred_contact", e.target.value)}>
            {CONTACT.map(([v, l]) => (
              <option key={v} value={v}>{l}</option>
            ))}
          </Select>
        </Field>
        <p className="text-xs text-muted">Your e-mail ({form.email}) is never shown to buyers.</p>
      </Card>

      {error && <Alert tone="danger">{error}</Alert>}
      {done && <Alert tone="success">{done}</Alert>}
      <Button type="submit" size="lg" loading={busy}>Save profile</Button>
    </form>
  );
}
