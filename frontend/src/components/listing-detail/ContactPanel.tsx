"use client";

import { MessageCircle, PartyPopper, Phone, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import { Alert, Button, Field, Input, Textarea } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { track } from "@/lib/insights";
import { routes } from "@/lib/routes";
import { ApiError, api } from "@/services/api";

type Contact = { in_app_only: boolean; phone: string | null; whatsapp: string | null; whatsapp_url: string | null; message?: string; safety_tip?: string };

/**
 * Contact the seller. Enquiries work for guests too; phone and WhatsApp appear only after
 * signing in and only if the seller allows them (Django decides, from the seller's preferences).
 */
export function ContactPanel({
  reference,
  title,
  sellerId,
  inSheet = false,
  onClose,
}: {
  reference: string;
  title: string;
  sellerId: number;
  /** inside the phone slide-up card: no outer card, no id */
  inSheet?: boolean;
  onClose?: () => void;
}) {
  const { user } = useSession();
  const path = usePathname();
  const [message, setMessage] = useState(`Hello, is "${title}" still available?`);
  const [guest, setGuest] = useState({ buyer_name: "", buyer_phone: "", buyer_email: "" });
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [conversation, setConversation] = useState<number | null>(null);
  const [contact, setContact] = useState<Contact | null>(null);
  const [revealing, setRevealing] = useState(false);

  if (user && user.id === sellerId) {
    return (
      <div id={inSheet ? undefined : "contact"} className={inSheet ? "" : "rounded-card border border-line bg-white p-5 shadow-card"}>
        <h2 className="text-lg font-bold text-navy-800">This is your advert</h2>
        <p className="mt-1 text-sm text-muted">Buyers see the contact form here. Manage the advert from your dashboard.</p>
        <Link href={routes.dashboard} className="mt-3 inline-flex font-semibold text-emerald-700 hover:underline">Go to my dashboard</Link>
      </div>
    );
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    setState("sending");
    setError("");
    setFieldErrors({});
    try {
      const res = await api.post<{ conversation_id?: number | null }>(`listings/${reference}/inquire/`, { message, ...(user ? {} : guest) });
      setConversation(res.conversation_id ?? null);
      setState("sent");
    } catch (err) {
      setState("idle");
      if (err instanceof ApiError) {
        setError(err.message);
        setFieldErrors(err.fields);
      } else setError("Could not send. Please try again.");
    }
  }

  async function reveal() {
    setRevealing(true);
    setError("");
    try {
      setContact(await api.get<Contact>(`listings/${reference}/contact/`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the contact details.");
    } finally {
      setRevealing(false);
    }
  }

  return (
    <div id={inSheet ? undefined : "contact"} className={inSheet ? "space-y-4" : "space-y-4 rounded-card border border-line bg-white p-5 shadow-card"}>
      <h2 className="text-lg font-bold text-navy-800">Contact the seller</h2>

      {state === "sent" ? (
        <ThankYou
          name={user?.first_name || guest.buyer_name.trim().split(" ")[0]}
          guest={!user}
          conversation={conversation}
          onKeepBrowsing={() => {
            if (onClose) onClose();
            else document.getElementById("similar-h")?.scrollIntoView({ behavior: "smooth" });
          }}
          onAnother={() => {
            setState("idle");
            setMessage("");
          }}
        />
      ) : (
        <form onSubmit={send} className="space-y-3">
          <Field label="Your message" htmlFor="enq-msg" error={fieldErrors.message}>
            <Textarea id="enq-msg" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={2000} required className="min-h-24" />
          </Field>
          {!user && (
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Your name" htmlFor="enq-name" error={fieldErrors.buyer_name}>
                <Input id="enq-name" value={guest.buyer_name} onChange={(e) => setGuest({ ...guest, buyer_name: e.target.value })} autoComplete="name" />
              </Field>
              <Field label="Phone" htmlFor="enq-phone" error={fieldErrors.buyer_phone}>
                <Input id="enq-phone" value={guest.buyer_phone} onChange={(e) => setGuest({ ...guest, buyer_phone: e.target.value })} inputMode="tel" autoComplete="tel" placeholder="07..." />
              </Field>
              <div className="sm:col-span-2">
                <Field label="E-mail (optional)" htmlFor="enq-email" error={fieldErrors.buyer_email}>
                  <Input id="enq-email" type="email" value={guest.buyer_email} onChange={(e) => setGuest({ ...guest, buyer_email: e.target.value })} autoComplete="email" />
                </Field>
              </div>
            </div>
          )}
          <Button type="submit" loading={state === "sending"} className="w-full" icon={<MessageCircle className="size-4" />}>
            Send enquiry
          </Button>
        </form>
      )}

      <div className="border-t border-line pt-4">
        {contact ? (
          contact.in_app_only ? (
            <Alert>{contact.message || "This seller prefers ESOKONI messages."}</Alert>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2">
              {contact.phone && (
                <a href={`tel:${contact.phone}`} onClick={() => track({ type: "call", ref: reference })} className="inline-flex h-11 items-center justify-center gap-2 rounded-control bg-navy-800 font-semibold text-white hover:bg-navy-700">
                  <Phone className="size-4" aria-hidden="true" />
                  {contact.phone}
                </a>
              )}
              {contact.whatsapp_url && (
                <a href={contact.whatsapp_url} target="_blank" rel="noopener noreferrer" onClick={() => track({ type: "whatsapp", ref: reference })} className="inline-flex h-11 items-center justify-center gap-2 rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
                  <MessageCircle className="size-4" aria-hidden="true" />
                  WhatsApp
                </a>
              )}
            </div>
          )
        ) : user ? (
          <Button type="button" variant="outline" onClick={reveal} loading={revealing} className="w-full" icon={<Phone className="size-4" />}>
            Show phone and WhatsApp
          </Button>
        ) : (
          <Link href={routes.login(path)} className="flex h-11 items-center justify-center gap-2 rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50">
            <Phone className="size-4" aria-hidden="true" />
            Sign in to see the phone number
          </Link>
        )}
        {error && <p className="mt-2 text-sm text-danger" role="alert">{error}</p>}
      </div>

      <p className="flex gap-2 rounded-control bg-surface p-3 text-xs text-muted">
        <ShieldCheck className="size-4 shrink-0 text-emerald-700" aria-hidden="true" />
        {contact?.safety_tip || "Meet in a public place, inspect the item before paying, and never send money in advance."}{" "}
        <Link href="/pages/safety-tips" className="font-semibold text-emerald-700">More tips</Link>
      </p>
    </div>
  );
}

function ThankYou({
  name,
  guest,
  conversation,
  onKeepBrowsing,
  onAnother,
}: {
  name?: string;
  guest: boolean;
  conversation: number | null;
  onKeepBrowsing: () => void;
  onAnother: () => void;
}) {
  return (
    <div role="status" className="space-y-4 rounded-card bg-emerald-50 p-5 text-center">
      <Fireworks />
      <span className="mx-auto grid size-14 place-items-center rounded-full bg-emerald-700 text-white">
        <PartyPopper className="size-7" aria-hidden="true" />
      </span>
      <div>
        <p className="text-xl font-extrabold text-navy-800">Thank you{name ? `, ${name}` : ""}! 🎉</p>
        <p className="mt-2 text-sm text-ink">
          Your message has been sent. The seller will reply in your ESOKONI messages{guest ? " or by the phone/e-mail you gave" : ""}.
        </p>
      </div>
      <div className="grid gap-2">
        {conversation && (
          <Link href={`${routes.messages}/${conversation}`} className="flex h-11 items-center justify-center rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
            Open the conversation
          </Link>
        )}
        <button suppressHydrationWarning type="button" onClick={onKeepBrowsing} className="flex h-11 items-center justify-center rounded-control border border-navy-200 bg-white font-semibold text-navy-800 hover:bg-navy-50">
          Keep browsing
        </button>
        <button suppressHydrationWarning type="button" onClick={onAnother} className="text-sm font-semibold text-emerald-700 hover:underline">
          Send another message
        </button>
      </div>
    </div>
  );
}
