"use client";

import { Check, Flag, Link2, Share2 } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, Button, Field, Select, Textarea } from "@/components/ui";
import { FavouriteButton } from "@/components/listings/FavouriteButton";
import { useFavouriteRefs } from "@/hooks/useFavourites";
import { useSession } from "@/hooks/useSession";
import { track } from "@/lib/insights";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";

const REASONS: [string, string][] = [
  ["scam", "Suspected scam"], ["fake", "Fake advertisement"], ["wrong_description", "Incorrect description"],
  ["wrong_price", "Incorrect price"], ["misleading_photos", "Misleading photographs"], ["duplicate", "Duplicate advertisement"],
  ["stolen", "Suspected stolen goods"], ["prohibited", "Illegal or prohibited goods"], ["spam", "Spam"], ["other", "Other concern"],
];

/**
 * The page itself is cached, so the visit is counted from the browser: one call per visit
 * adds the view, records "recently viewed" for signed-in users and fills the heart.
 */
export function ViewTracker({ reference }: { reference: string }) {
  const { user, ready } = useSession();
  const { set } = useFavouriteRefs();
  useEffect(() => {
    if (!ready) return;
    api.get<{ saved?: boolean }>(`listings/${reference}/`).then((d) => {
      if (typeof d.saved === "boolean") set(reference, d.saved);
    }).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, user?.id, reference]);
  return null;
}

export function ShareButton({ url, title, text, reference }: { url: string; title: string; text: string; reference?: string }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  async function share() {
    if (reference) track({ type: "share", ref: reference });
    if (typeof navigator !== "undefined" && "share" in navigator) {
      try {
        await navigator.share({ title, text, url });
        return;
      } catch {
        /* cancelled: fall back to the menu */
      }
    }
    setOpen((v) => !v);
  }
  const enc = encodeURIComponent;
  const links = [
    ["WhatsApp", `https://wa.me/?text=${enc(`${text} ${url}`)}`],
    ["Facebook", `https://www.facebook.com/sharer/sharer.php?u=${enc(url)}`],
    ["X", `https://twitter.com/intent/tweet?text=${enc(text)}&url=${enc(url)}`],
    ["E-mail", `mailto:?subject=${enc(title)}&body=${enc(`${text} ${url}`)}`],
  ];
  return (
    <div className="relative">
      <Button type="button" variant="outline" size="sm" onClick={share} icon={<Share2 className="size-4" />}>
        Share
      </Button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-48 rounded-card border border-line bg-white py-1 shadow-lift">
          {links.map(([label, href]) => (
            <a key={label} href={href} target="_blank" rel="noopener noreferrer" className="block px-4 py-2 text-sm hover:bg-navy-50" onClick={() => setOpen(false)}>
              {label}
            </a>
          ))}
          <button suppressHydrationWarning
            type="button"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(url);
                setCopied(true);
              } catch {
                /* clipboard blocked */
              }
            }}
            className="flex w-full items-center gap-2 border-t border-line px-4 py-2 text-left text-sm hover:bg-navy-50"
          >
            {copied ? <Check className="size-4 text-emerald-700" /> : <Link2 className="size-4" />}
            {copied ? "Link copied" : "Copy link"}
          </button>
        </div>
      )}
    </div>
  );
}

export function SaveButton({ reference }: { reference: string }) {
  const { refs } = useFavouriteRefs();
  return (
    <span className="inline-flex items-center gap-2 text-sm font-semibold text-navy-800">
      <FavouriteButton reference={reference} className="static shadow-none ring-1 ring-line" />
      {refs.has(reference) ? "Saved" : "Save"}
    </span>
  );
}

/** Report an advert, a business or a seller. Opens a short form; sign-in needed. */
export function ReportButton({
  reference,
  targetType = "listing",
  label = "Report this advert",
}: {
  reference: string;
  targetType?: "listing" | "business" | "user" | "conversation";
  label?: string;
}) {
  const { user } = useSession();
  const router = useRouter();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("scam");
  const [details, setDetails] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "done">("idle");
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setState("sending");
    setError("");
    try {
      await api.post("reports/", { target_type: targetType, target: reference, reason, details });
      setState("done");
    } catch (err) {
      setState("idle");
      setError(err instanceof ApiError ? Object.values(err.fields)[0] || err.message : "Could not send the report.");
    }
  }

  return (
    <div>
      <button suppressHydrationWarning
        type="button"
        onClick={() => (user ? setOpen((v) => !v) : router.push(routes.login(path)))}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-danger"
      >
        <Flag className="size-4" aria-hidden="true" />
        {label}
      </button>
      {open && (
        <div className="mt-3 rounded-card border border-line bg-white p-4 shadow-card">
          {state === "done" ? (
            <Alert tone="success" title="Thank you">Our team will look into it. You can follow the outcome under My reports.</Alert>
          ) : (
            <form onSubmit={submit} className="space-y-3">
              <Field label="What is wrong?" htmlFor="rep-reason">
                <Select id="rep-reason" value={reason} onChange={(e) => setReason(e.target.value)}>
                  {REASONS.map(([v, l]) => (
                    <option key={v} value={v}>{l}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Details" htmlFor="rep-details" hint={reason === "other" ? "Please describe the problem." : "Optional"}>
                <Textarea id="rep-details" value={details} onChange={(e) => setDetails(e.target.value)} maxLength={2000} className="min-h-20" />
              </Field>
              {error && <p className="text-sm text-danger" role="alert">{error}</p>}
              <div className="flex gap-2">
                <Button type="submit" variant="danger" size="sm" loading={state === "sending"}>Send report</Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => setOpen(false)}>Cancel</Button>
              </div>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
