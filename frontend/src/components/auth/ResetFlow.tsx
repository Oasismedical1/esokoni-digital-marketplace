"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert, Button, Field, Input } from "@/components/ui";
import { routes } from "@/lib/routes";
import { authService } from "@/services/auth";

import { CodeInput, errorsFrom, PasswordInput } from "./inputs";

/** Forgot password: code by e-mail or by SMS to a verified phone, then a new password. */
export function ResetFlow() {
  const router = useRouter();
  const [by, setBy] = useState<"email" | "phone">("email");
  const [who, setWho] = useState("");
  const [step, setStep] = useState<1 | 2>(1);
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const target = by === "email" ? { email: who.trim() } : { phone_number: who.trim() };

  async function request(e?: React.FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setError("");
    try {
      setInfo((await authService.requestPasswordReset(target)).detail);
      setStep(2);
    } catch (err) {
      setError(errorsFrom(err).message);
    } finally {
      setBusy(false);
    }
  }

  async function confirm(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setFields({});
    try {
      await authService.confirmPasswordReset({ ...target, code, new_password: pw, new_password_confirm: pw2 });
      router.replace(`${routes.login()}?reset=1`);
    } catch (err) {
      const r = errorsFrom(err);
      setError(r.message);
      setFields(r.fields);
      setBusy(false);
    }
  }

  if (step === 1) {
    return (
      <form onSubmit={request} className="space-y-4">
        <div role="tablist" className="grid grid-cols-2 rounded-control bg-surface p-1 text-sm font-semibold">
          {(["email", "phone"] as const).map((k) => (
            <button suppressHydrationWarning
              key={k}
              type="button"
              role="tab"
              aria-selected={by === k}
              onClick={() => {
                setBy(k);
                setWho("");
              }}
              className={by === k ? "rounded-[8px] bg-white py-2 text-navy-800 shadow-card" : "py-2 text-muted"}
            >
              {k === "email" ? "By e-mail" : "By SMS"}
            </button>
          ))}
        </div>
        {error && <Alert tone="danger">{error}</Alert>}
        <Field
          label={by === "email" ? "E-mail address" : "Verified phone number"}
          htmlFor="rs-who"
          hint={by === "phone" ? "Only works if you verified this number on your account." : undefined}
        >
          <Input
            id="rs-who"
            type={by === "email" ? "email" : "tel"}
            inputMode={by === "email" ? "email" : "tel"}
            value={who}
            onChange={(e) => setWho(e.target.value)}
            autoComplete={by === "email" ? "email" : "tel"}
            placeholder={by === "email" ? "you@example.com" : "0772 123456"}
            required
            autoFocus
          />
        </Field>
        <Button type="submit" size="lg" loading={busy} className="w-full" disabled={!who.trim()}>
          Send me a code
        </Button>
        <p className="text-center text-sm">
          <Link href={routes.login()} className="font-semibold text-emerald-700 hover:underline">Back to sign in</Link>
        </p>
      </form>
    );
  }

  return (
    <form onSubmit={confirm} className="space-y-4">
      <Alert>{info}</Alert>
      {error && !Object.keys(fields).length && <Alert tone="danger">{error}</Alert>}
      <Field label="Code" htmlFor="rs-code">
        <CodeInput id="rs-code" value={code} onChange={setCode} />
      </Field>
      <Field label="New password" htmlFor="rs-pw" error={fields.new_password} hint="At least 8 characters, not only numbers.">
        <PasswordInput id="rs-pw" value={pw} onChange={setPw} autoComplete="new-password" error={fields.new_password} />
      </Field>
      <Field label="Repeat new password" htmlFor="rs-pw2" error={fields.new_password_confirm}>
        <PasswordInput id="rs-pw2" value={pw2} onChange={setPw2} autoComplete="new-password" error={fields.new_password_confirm} />
      </Field>
      <Button type="submit" size="lg" loading={busy} className="w-full" disabled={code.length !== 6}>
        Change password
      </Button>
      <div className="flex justify-between text-sm">
        <button suppressHydrationWarning type="button" onClick={() => request()} disabled={busy} className="font-semibold text-emerald-700 hover:underline">
          Send a new code
        </button>
        <button suppressHydrationWarning type="button" onClick={() => setStep(1)} className="text-muted hover:underline">
          Use another {by === "email" ? "e-mail" : "number"}
        </button>
      </div>
    </form>
  );
}
