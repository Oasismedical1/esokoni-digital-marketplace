"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { errorsFrom, PasswordInput } from "@/components/auth/inputs";
import { Alert, Button, Card, Field } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { authService } from "@/services/auth";
import { api } from "@/services/api";

type TwoFactor = { required: boolean; authenticator_enabled: boolean; recovery_codes_left: number };

function Status({ ok, label, okText, badText }: { ok: boolean; label: string; okText: string; badText: string }) {
  return (
    <div className="flex items-center justify-between gap-3 py-3">
      <div>
        <p className="font-semibold text-navy-800">{label}</p>
        <p className={`text-sm ${ok ? "text-emerald-700" : "text-gold-700"}`}>{ok ? okText : badText}</p>
      </div>
      {ok ? (
        <CheckCircle2 className="size-5 text-emerald-700" aria-hidden="true" />
      ) : (
        <Link href="/auth/verify" className="rounded-control bg-navy-800 px-3 py-1.5 text-sm font-semibold text-white hover:bg-navy-700">Verify</Link>
      )}
    </div>
  );
}

export function SecuritySettings() {
  const { user } = useSession();
  const tf = useQuery({ queryKey: ["2fa", user?.id], enabled: Boolean(user), queryFn: () => api.get<TwoFactor>("auth/2fa/") });
  const [old, setOld] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});

  if (!user) return null;

  async function change(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setDone("");
    setError("");
    setFields({});
    try {
      await authService.changePassword(old, pw, pw2); // new sign-in comes back and is kept; other devices are signed out
      setOld("");
      setPw("");
      setPw2("");
      setDone("Password changed. You stay signed in here; other phones and computers were signed out.");
    } catch (err) {
      const r = errorsFrom(err);
      setFields(r.fields);
      if (!Object.keys(r.fields).length) setError(r.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <Card className="divide-y divide-line px-5">
        <Status ok={user.email_verified} label={`E-mail: ${user.email}`} okText="Confirmed" badText="Not confirmed yet" />
        <Status ok={user.phone_verified} label={`Phone: ${user.phone_number || "none"}`} okText="Verified - buyers see a verified badge" badText="Not verified yet" />
      </Card>

      <Card className="p-5">
        <h2 className="flex items-center gap-2 font-bold text-navy-800">
          <KeyRound className="size-5 text-emerald-700" aria-hidden="true" /> Change password
        </h2>
        <form onSubmit={change} className="mt-4 max-w-md space-y-4">
          <Field label="Current password" htmlFor="s-old" error={fields.old_password}>
            <PasswordInput id="s-old" value={old} onChange={setOld} autoComplete="current-password" error={fields.old_password} />
          </Field>
          <Field label="New password" htmlFor="s-new" error={fields.new_password} hint="At least 8 characters, not only numbers.">
            <PasswordInput id="s-new" value={pw} onChange={setPw} autoComplete="new-password" error={fields.new_password} />
          </Field>
          <Field label="Repeat new password" htmlFor="s-new2" error={fields.new_password_confirm}>
            <PasswordInput id="s-new2" value={pw2} onChange={setPw2} autoComplete="new-password" error={fields.new_password_confirm} />
          </Field>
          {error && <Alert tone="danger">{error}</Alert>}
          {done && <Alert tone="success">{done}</Alert>}
          <Button type="submit" loading={busy} disabled={!old || !pw || !pw2}>Change password</Button>
        </form>
      </Card>

      {tf.data && (tf.data.required || tf.data.authenticator_enabled) && (
        <Card className="p-5">
          <h2 className="flex items-center gap-2 font-bold text-navy-800">
            <ShieldAlert className="size-5 text-emerald-700" aria-hidden="true" /> Two-step sign-in (staff)
          </h2>
          <p className="mt-2 text-sm text-muted">
            {tf.data.authenticator_enabled
              ? `Authenticator app switched on. ${tf.data.recovery_codes_left} recovery codes left.`
              : "You confirm each sign-in with a code by SMS or e-mail. An authenticator app is faster and works offline."}
          </p>
          <Link href="/auth/two-factor?setup=1&next=/settings?tab=security" className="mt-3 inline-flex font-semibold text-emerald-700 hover:underline">
            {tf.data.authenticator_enabled ? "Set up a new phone" : "Set up an authenticator app"}
          </Link>
        </Card>
      )}
    </div>
  );
}
