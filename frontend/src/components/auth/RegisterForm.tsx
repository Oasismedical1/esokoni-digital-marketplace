"use client";

import { ArrowLeft, Briefcase, Car, Check, Store, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Field, Input } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { safeNext } from "@/lib/safe-next";
import { queueWelcome } from "@/lib/welcome";
import { authService } from "@/services/auth";
import type { AccountType } from "@/types/api";

import { errorsFrom, PasswordInput } from "./inputs";

const TYPES: { value: AccountType; title: string; text: string; icon: typeof UserRound }[] = [
  { value: "individual", title: "Individual", text: "Buy and sell personally", icon: UserRound },
  { value: "business", title: "Business", text: "Create a business storefront", icon: Store },
  { value: "dealer", title: "Dealer", text: "Manage dealer advertisements", icon: Car },
  { value: "agent", title: "Agent", text: "Advertise on behalf of clients", icon: Briefcase },
];

export function RegisterForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { signIn } = useSession();
  const preset = TYPES.find((t) => t.value === params.get("type"))?.value;
  const [step, setStep] = useState<1 | 2>(preset ? 2 : 1);
  const [form, setForm] = useState({
    account_type: (preset || "individual") as AccountType,
    first_name: "",
    last_name: "",
    email: "",
    phone_number: "",
    password: "",
    password_confirm: "",
    accepted_terms: false,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) => setForm((f) => ({ ...f, [k]: v }));
  const chosen = TYPES.find((t) => t.value === form.account_type)!;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setFields({});
    if (form.password !== form.password_confirm) {
      setFields({ password_confirm: "The two passwords do not match." });
      return;
    }
    if (!form.accepted_terms) {
      setFields({ accepted_terms: "Please accept the Terms and Privacy Policy." });
      return;
    }
    setBusy(true);
    try {
      await authService.register({ ...form, email: form.email.trim().toLowerCase(), phone_number: form.phone_number.trim() });
      await signIn(form.email.trim().toLowerCase(), form.password);
      queueWelcome({ name: form.first_name, kind: "register" });
      const next = safeNext(params.get("next"), "");
      router.replace(`/auth/verify?new=1${next ? `&next=${encodeURIComponent(next)}` : ""}`);
    } catch (err) {
      const r = errorsFrom(err);
      setError(Object.keys(r.fields).length ? "Please correct the highlighted details." : r.message);
      setFields(r.fields);
      setBusy(false);
    }
  }

  if (step === 1) {
    return (
      <div className="space-y-4">
        <h2 className="font-bold text-navy-800">Choose how you intend to use ESOKONI</h2>
        <div role="radiogroup" aria-label="Account type" className="grid gap-3 sm:grid-cols-2">
          {TYPES.map(({ value, title, text, icon: Icon }) => {
            const on = form.account_type === value;
            return (
              <button suppressHydrationWarning
                key={value}
                type="button"
                role="radio"
                aria-checked={on}
                onClick={() => set("account_type", value)}
                className={cn(
                  "relative flex items-start gap-3 rounded-card border-2 p-4 text-left transition",
                  on ? "border-emerald-600 bg-emerald-50" : "border-line hover:border-navy-200",
                )}
              >
                <span className={cn("grid size-10 shrink-0 place-items-center rounded-full", on ? "bg-emerald-700 text-white" : "bg-navy-50 text-navy-800")}>
                  <Icon className="size-5" aria-hidden="true" />
                </span>
                <span>
                  <span className="block font-bold text-navy-800">{title}</span>
                  <span className="block text-sm text-muted">{text}</span>
                </span>
                {on && <Check className="absolute right-3 top-3 size-5 text-emerald-700" aria-hidden="true" />}
              </button>
            );
          })}
        </div>
        <p className="text-sm text-muted">Every account can buy and sell. You can add a business later without registering again.</p>
        <Button type="button" size="lg" className="w-full" onClick={() => setStep(2)}>
          Continue as {chosen.title.toLowerCase()}
        </Button>
        <p className="text-center text-sm text-muted">
          Already registered?{" "}
          <Link href={routes.login(params.get("next") || undefined)} className="font-semibold text-emerald-700 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <button suppressHydrationWarning type="button" onClick={() => setStep(1)} className="inline-flex items-center gap-1.5 text-sm font-semibold text-navy-800 hover:underline">
        <ArrowLeft className="size-4" aria-hidden="true" />
        {chosen.title} account · change
      </button>
      {error && <Alert tone="danger">{error}</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="First name" htmlFor="reg-first" error={fields.first_name} required>
          <Input id="reg-first" value={form.first_name} onChange={(e) => set("first_name", e.target.value)} autoComplete="given-name" error={fields.first_name} required />
        </Field>
        <Field label="Last name" htmlFor="reg-last" error={fields.last_name} required>
          <Input id="reg-last" value={form.last_name} onChange={(e) => set("last_name", e.target.value)} autoComplete="family-name" error={fields.last_name} required />
        </Field>
      </div>
      <Field label="E-mail address" htmlFor="reg-email" error={fields.email} required hint="We send a confirmation code here.">
        <Input id="reg-email" type="email" value={form.email} onChange={(e) => set("email", e.target.value)} autoComplete="email" error={fields.email} required />
      </Field>
      <Field label="Phone number" htmlFor="reg-phone" error={fields.phone_number} required hint="Kept private. Buyers only see it if you allow it.">
        <Input id="reg-phone" value={form.phone_number} onChange={(e) => set("phone_number", e.target.value)} inputMode="tel" autoComplete="tel" placeholder="0772 123456" error={fields.phone_number} required />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Password" htmlFor="reg-pass" error={fields.password} required hint="At least 8 characters, not only numbers.">
          <PasswordInput id="reg-pass" value={form.password} onChange={(v) => set("password", v)} autoComplete="new-password" error={fields.password} />
        </Field>
        <Field label="Repeat password" htmlFor="reg-pass2" error={fields.password_confirm} required>
          <PasswordInput id="reg-pass2" value={form.password_confirm} onChange={(v) => set("password_confirm", v)} autoComplete="new-password" error={fields.password_confirm} />
        </Field>
      </div>
      <div>
        <label className="flex items-start gap-3 text-sm">
          <input suppressHydrationWarning type="checkbox" checked={form.accepted_terms} onChange={(e) => set("accepted_terms", e.target.checked)} className="mt-0.5 size-5 accent-emerald-700" />
          <span>
            I accept the{" "}
            <Link href="/policies/terms" target="_blank" className="font-semibold text-emerald-700 underline">Terms of Use</Link> and{" "}
            <Link href="/policies/privacy" target="_blank" className="font-semibold text-emerald-700 underline">Privacy Policy</Link>.
          </span>
        </label>
        {fields.accepted_terms && <p className="mt-1 text-sm text-danger" role="alert">{fields.accepted_terms}</p>}
      </div>
      <Button type="submit" size="lg" loading={busy} className="w-full">
        Create my account
      </Button>
    </form>
  );
}
