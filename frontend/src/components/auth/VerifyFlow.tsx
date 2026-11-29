"use client";

import { CheckCircle2, Mail, Megaphone, Search, Smartphone, Store } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, Button, ButtonLink, Field, Input, Spinner } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { routes } from "@/lib/routes";
import { safeNext } from "@/lib/safe-next";
import { authService } from "@/services/auth";
import type { User } from "@/types/api";

import { CodeInput, errorsFrom } from "./inputs";

type Kind = "email" | "phone";

function CodeCard({ kind, user, onDone }: { kind: Kind; user: User; onDone: () => Promise<unknown> }) {
  const done = kind === "email" ? user.email_verified : user.phone_verified;
  const [sent, setSent] = useState(kind === "email"); // the e-mail code is sent when the account is created
  const [phone, setPhone] = useState(user.phone_number);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState<"" | "send" | "check">("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const Icon = kind === "email" ? Mail : Smartphone;

  async function send() {
    setBusy("send");
    setError("");
    try {
      const r = kind === "email" ? await authService.requestEmailCode() : await authService.requestPhoneCode(phone);
      setMsg(r.detail);
      setSent(true);
    } catch (err) {
      setError(errorsFrom(err).message);
    } finally {
      setBusy("");
    }
  }

  async function check(e: React.FormEvent) {
    e.preventDefault();
    setBusy("check");
    setError("");
    try {
      if (kind === "email") await authService.confirmEmailCode(code);
      else await authService.confirmPhoneCode(code, phone);
      await onDone();
    } catch (err) {
      setError(errorsFrom(err).message);
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="rounded-card border border-line p-5">
      <div className="flex items-center gap-3">
        <span className={`grid size-10 place-items-center rounded-full ${done ? "bg-emerald-700 text-white" : "bg-navy-50 text-navy-800"}`}>
          {done ? <CheckCircle2 className="size-5" /> : <Icon className="size-5" />}
        </span>
        <div className="min-w-0">
          <h2 className="font-bold text-navy-800">{kind === "email" ? "Confirm your e-mail" : "Verify your phone number"}</h2>
          <p className="truncate text-sm text-muted">{kind === "email" ? user.email : user.phone_number || "No phone number yet"}</p>
        </div>
      </div>
      {done ? (
        <p className="mt-3 text-sm font-semibold text-emerald-700">{kind === "email" ? "E-mail confirmed." : "Phone number verified. Buyers see a verified badge on your adverts."}</p>
      ) : (
        <div className="mt-4 space-y-3">
          {!sent ? (
            <>
              {kind === "phone" && (
                <Field label="Phone number" htmlFor="v-phone" hint="We send a 6-digit code by SMS.">
                  <Input id="v-phone" value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" autoComplete="tel" placeholder="0772 123456" />
                </Field>
              )}
              <Button type="button" variant="outline" onClick={send} loading={busy === "send"}>
                Send me a code
              </Button>
            </>
          ) : (
            <form onSubmit={check} className="space-y-3">
              <p className="text-sm text-muted">{msg || "We sent a 6-digit code to your e-mail when you registered. It is valid for 10 minutes."}</p>
              <Field label="Code" htmlFor={`v-code-${kind}`}>
                <CodeInput id={`v-code-${kind}`} value={code} onChange={setCode} />
              </Field>
              <div className="flex flex-wrap items-center gap-3">
                <Button type="submit" loading={busy === "check"} disabled={code.length !== 6}>
                  Confirm
                </Button>
                <button suppressHydrationWarning type="button" onClick={send} disabled={busy !== ""} className="text-sm font-semibold text-emerald-700 hover:underline">
                  Send a new code
                </button>
              </div>
            </form>
          )}
          {error && <p className="text-sm text-danger" role="alert">{error}</p>}
        </div>
      )}
    </div>
  );
}

function NextSteps({ user, next }: { user: User; next: string }) {
  if (next) {
    return (
      <ButtonLink href={next} size="lg" className="w-full">
        Continue where you left off
      </ButtonLink>
    );
  }
  const business = user.account_type === "business";
  const steps = [
    business
      ? { href: "/dashboard/business/new", icon: Store, title: "Set up your business storefront", text: "Name, logo, location and contacts. Verified businesses get a badge." }
      : { href: routes.postAd, icon: Megaphone, title: "Post your first advert", text: "Photos, price and location. Free adverts go live after a quick check." },
    ...(business ? [{ href: routes.postAd, icon: Megaphone, title: "Post an advert", text: "Adverts can be posted under your business or yourself." }] : []),
    { href: routes.search(), icon: Search, title: "Find what you need", text: "Search across Uganda and save searches to get alerts." },
  ];
  return (
    <div className="space-y-3">
      <h2 className="font-bold text-navy-800">What next?</h2>
      {steps.map(({ href, icon: Icon, title, text }) => (
        <Link key={href} href={href} className="flex items-start gap-3 rounded-card border border-line p-4 hover:border-emerald-600 hover:bg-emerald-50">
          <Icon className="mt-0.5 size-5 shrink-0 text-emerald-700" aria-hidden="true" />
          <span>
            <span className="block font-semibold text-navy-800">{title}</span>
            <span className="block text-sm text-muted">{text}</span>
          </span>
        </Link>
      ))}
      <Link href={routes.dashboard} className="block pt-1 text-center text-sm font-semibold text-emerald-700 hover:underline">
        Go to my dashboard
      </Link>
    </div>
  );
}

export function VerifyFlow() {
  const { user, ready, reload } = useSession();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"), "");
  const isNew = params.get("new") === "1";

  useEffect(() => {
    if (ready && !user) router.replace(routes.login("/auth/verify"));
  }, [ready, user, router]);

  if (!user) return <Spinner />;
  const both = user.email_verified && user.phone_verified;
  return (
    <div className="space-y-5">
      {isNew && (
        <Alert tone="success" title="Your account is ready">
          Confirm your contacts now, or skip and do it later from your settings.
        </Alert>
      )}
      <CodeCard kind="email" user={user} onDone={reload} />
      <CodeCard kind="phone" user={user} onDone={reload} />
      {!both && <p className="text-sm text-muted">You can skip this for now. Some actions, like posting adverts or SMS alerts, may ask you to verify first.</p>}
      <NextSteps user={user} next={next} />
    </div>
  );
}
