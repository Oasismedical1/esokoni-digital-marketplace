"use client";

import { LogIn } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, Button, Field, Input } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { routes } from "@/lib/routes";
import { safeNext } from "@/lib/safe-next";
import { queueWelcome } from "@/lib/welcome";
import { api } from "@/services/api";

import { errorsFrom, PasswordInput } from "./inputs";

type TwoFactorStatus = { required: boolean; verified_now: boolean };

/** After signing in, staff with two-step sign-in switched on confirm with a code first. */
export async function afterSignIn(router: { replace: (h: string) => void }, next: string) {
  const tf = await api.get<TwoFactorStatus>("auth/2fa/").catch(() => null);
  if (tf?.required && !tf.verified_now) router.replace(`/auth/two-factor?next=${encodeURIComponent(next)}`);
  else router.replace(next);
}

export function LoginForm() {
  const { user, ready, signIn } = useSession();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (ready && user && !busy) router.replace(next); // already signed in
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, user]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const u = await signIn(email.trim(), password);
      queueWelcome({ name: u.first_name || u.full_name || "", kind: "login" });
      await afterSignIn(router, next);
    } catch (err) {
      const { message } = errorsFrom(err);
      setError(message.startsWith("No active account") ? "The e-mail or password is not right." : message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      {params.get("reset") === "1" && <Alert tone="success">Password changed. Sign in with your new password.</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label="E-mail address" htmlFor="login-email">
        <Input id="login-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required autoFocus />
      </Field>
      <Field label="Password" htmlFor="login-password">
        <PasswordInput id="login-password" value={password} onChange={setPassword} autoComplete="current-password" />
      </Field>
      <div className="flex justify-end">
        <Link href="/auth/forgot-password" className="text-sm font-semibold text-emerald-700 hover:underline">
          Forgot your password?
        </Link>
      </div>
      <Button type="submit" size="lg" loading={busy} className="w-full" icon={<LogIn className="size-5" />}>
        Sign in
      </Button>
      <p className="text-center text-sm text-muted">
        New to ESOKONI?{" "}
        <Link href={`${routes.register}${params.get("next") ? `?next=${encodeURIComponent(next)}` : ""}`} className="font-semibold text-emerald-700 hover:underline">
          Create a free account
        </Link>
      </p>
    </form>
  );
}
