"use client";

import { Copy, KeyRound, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, Button, Field, Input, Spinner } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { safeNext } from "@/lib/safe-next";
import { api } from "@/services/api";

import { CodeInput, errorsFrom } from "./inputs";

type Status = { required: boolean; authenticator_enabled: boolean; recovery_codes_left: number; verified_now: boolean; methods: string[] };
type Method = "authenticator" | "message" | "recovery";

/** Staff confirm their sign-in with a second step: an authenticator app, a code by SMS/e-mail, or a recovery code. */
function Verify({ status, onVerified }: { status: Status; onVerified: () => void }) {
  const [method, setMethod] = useState<Method>(status.authenticator_enabled ? "authenticator" : "message");
  const [code, setCode] = useState("");
  const [recovery, setRecovery] = useState("");
  const [busy, setBusy] = useState<"" | "send" | "check">("");
  const [info, setInfo] = useState("");
  const [error, setError] = useState("");

  async function send() {
    setBusy("send");
    setError("");
    try {
      setInfo((await api.post<{ detail: string }>("auth/2fa/send-code/")).detail);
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
      await api.post("auth/2fa/verify/", method === "recovery" ? { recovery_code: recovery.trim() } : { code });
      onVerified();
    } catch (err) {
      setError(errorsFrom(err).message);
      setBusy("");
    }
  }

  const tabs: [Method, string][] = [
    ...(status.authenticator_enabled ? ([["authenticator", "Authenticator app"]] as [Method, string][]) : []),
    ["message", "Code by SMS / e-mail"],
    ...(status.authenticator_enabled ? ([["recovery", "Recovery code"]] as [Method, string][]) : []),
  ];

  return (
    <form onSubmit={check} className="space-y-4">
      {tabs.length > 1 && (
        <div role="tablist" className="flex flex-wrap gap-2">
          {tabs.map(([k, label]) => (
            <button suppressHydrationWarning
              key={k}
              type="button"
              role="tab"
              aria-selected={method === k}
              onClick={() => {
                setMethod(k);
                setError("");
              }}
              className={cn("rounded-full border px-3 py-1.5 text-sm font-semibold", method === k ? "border-navy-800 bg-navy-800 text-white" : "border-line text-navy-800 hover:bg-navy-50")}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {method === "authenticator" && <p className="text-sm text-muted">Open your authenticator app and type the 6-digit code shown for ESOKONI.</p>}
      {method === "message" && (
        <div className="space-y-2">
          <p className="text-sm text-muted">{info || "We will send a 6-digit code to your verified phone, or to your e-mail."}</p>
          <Button type="button" variant="outline" size="sm" onClick={send} loading={busy === "send"}>
            {info ? "Send again" : "Send me a code"}
          </Button>
        </div>
      )}
      {method === "recovery" ? (
        <Field label="Recovery code" htmlFor="tf-rec" hint={`One of the codes you saved, like ab12-cd34. ${status.recovery_codes_left} left.`}>
          <Input id="tf-rec" value={recovery} onChange={(e) => setRecovery(e.target.value)} autoComplete="off" className="font-mono" required />
        </Field>
      ) : (
        <Field label="Code" htmlFor="tf-code">
          <CodeInput id="tf-code" value={code} onChange={setCode} />
        </Field>
      )}
      {error && <Alert tone="danger">{error}</Alert>}
      <Button type="submit" size="lg" className="w-full" loading={busy === "check"} disabled={method === "recovery" ? !recovery.trim() : code.length !== 6}>
        Confirm sign-in
      </Button>
    </form>
  );
}

function Setup({ onDone }: { onDone: () => void }) {
  const [data, setData] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  async function start() {
    setBusy(true);
    setError("");
    try {
      setData(await api.post<{ secret: string; otpauth_uri: string }>("auth/2fa/setup/"));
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
    try {
      setCodes((await api.post<{ recovery_codes: string[] }>("auth/2fa/setup/confirm/", { code })).recovery_codes);
    } catch (err) {
      setError(errorsFrom(err).message);
    } finally {
      setBusy(false);
    }
  }

  if (codes) {
    const text = `ESOKONI recovery codes (each works once)\n\n${codes.join("\n")}\n`;
    return (
      <div className="space-y-4">
        <Alert tone="success" title="Authenticator switched on">Save these recovery codes now. Each one works once if you lose your phone. They will not be shown again.</Alert>
        <ol className="grid grid-cols-2 gap-2 rounded-card bg-surface p-4 font-mono text-sm">
          {codes.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ol>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            icon={<Copy className="size-4" />}
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(text);
                setCopied(true);
              } catch {
                /* blocked */
              }
            }}
          >
            {copied ? "Copied" : "Copy"}
          </Button>
          <a
            href={`data:text/plain;charset=utf-8,${encodeURIComponent(text)}`}
            download="esokoni-recovery-codes.txt"
            className="inline-flex h-9 items-center rounded-control border border-navy-200 px-3 text-sm font-semibold text-navy-800 hover:bg-navy-50"
          >
            Download
          </a>
        </div>
        <Button type="button" size="lg" className="w-full" onClick={onDone}>
          I have saved them, continue
        </Button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="space-y-4">
        <p className="text-muted">
          Use an authenticator app such as Google Authenticator or Microsoft Authenticator. It works without network or SMS credit.
        </p>
        {error && <Alert tone="danger">{error}</Alert>}
        <Button type="button" size="lg" className="w-full" onClick={start} loading={busy} icon={<KeyRound className="size-5" />}>
          Set up the authenticator
        </Button>
      </div>
    );
  }

  return (
    <form onSubmit={confirm} className="space-y-4">
      <ol className="list-decimal space-y-3 pl-5 text-sm">
        <li>
          On this phone,{" "}
          <a href={data.otpauth_uri} className="font-semibold text-emerald-700 underline">open ESOKONI in your authenticator app</a>. On a computer, add an
          account in the app and type this key:
          <p className="mt-2 select-all break-all rounded-control bg-surface p-3 font-mono text-base tracking-wider">{data.secret.match(/.{1,4}/g)?.join(" ")}</p>
        </li>
        <li>Type the 6-digit code the app shows.</li>
      </ol>
      <Field label="Code from the app" htmlFor="tf-setup">
        <CodeInput id="tf-setup" value={code} onChange={setCode} />
      </Field>
      {error && <Alert tone="danger">{error}</Alert>}
      <Button type="submit" size="lg" className="w-full" loading={busy} disabled={code.length !== 6}>
        Switch on
      </Button>
    </form>
  );
}

export function TwoFactorFlow() {
  const { user, ready } = useSession();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [status, setStatus] = useState<Status | null>(null);
  const [mode, setMode] = useState<"verify" | "setup" | "offer">(params.get("setup") === "1" ? "setup" : "verify");

  useEffect(() => {
    if (!ready) return;
    if (!user) {
      router.replace(routes.login(`/auth/two-factor${params.get("setup") === "1" ? "?setup=1" : ""}`));
      return;
    }
    api
      .get<Status>("auth/2fa/")
      .then((s) => {
        if (!s.required && params.get("setup") !== "1") router.replace(next); // only staff need this step
        else setStatus(s);
      })
      .catch(() => router.replace(next));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, user?.id]);

  if (!status) return <Spinner />;
  if (mode === "setup") return <Setup onDone={() => router.replace(next)} />;
  if (mode === "offer" || (status.verified_now && mode === "verify")) {
    return (
      <div className="space-y-4">
        <Alert tone="success" title="Sign-in confirmed">
          <ShieldCheck className="mr-1 inline size-4" aria-hidden="true" />
          Thank you.
        </Alert>
        {!status.authenticator_enabled && (
          <div className="rounded-card border border-line p-4 text-sm">
            <p className="font-semibold text-navy-800">Faster next time</p>
            <p className="mt-1 text-muted">An authenticator app gives codes without waiting for SMS or e-mail.</p>
            <button suppressHydrationWarning type="button" onClick={() => setMode("setup")} className="mt-2 font-semibold text-emerald-700 hover:underline">
              Set up an authenticator app
            </button>
          </div>
        )}
        <Button type="button" size="lg" className="w-full" onClick={() => router.replace(next)}>
          Continue
        </Button>
      </div>
    );
  }
  return (
    <>
      <Verify
        status={status}
        onVerified={() => {
          if (status.authenticator_enabled) router.replace(next);
          else setMode("offer");
        }}
      />
      <p className="mt-6 text-center text-sm text-muted">
        Lost your phone and recovery codes? Contact the ESOKONI administrator.{" "}
        <Link href="/pages/contact" className="font-semibold text-emerald-700 hover:underline">Contact</Link>
      </p>
    </>
  );
}
