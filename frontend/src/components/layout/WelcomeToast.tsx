"use client";

import { PartyPopper, X } from "lucide-react";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { Fireworks } from "@/components/brand/Fireworks";
import { takeWelcome, type Welcome } from "@/lib/welcome";

/** Fireworks and a welcome card on the first page after signing in or registering. */
export function WelcomeToast() {
  const path = usePathname();
  const [w, setW] = useState<Welcome | null>(null);
  const [party, setParty] = useState(false);

  useEffect(() => {
    if (path.startsWith("/auth/login") || path.startsWith("/auth/two-factor")) return; // not yet through
    const next = takeWelcome();
    if (!next) return;
    setParty(firstToday(next.kind));
    setW(next);
  }, [path]);

  useEffect(() => {
    if (!w) return;
    const t = window.setTimeout(() => setW(null), 6000);
    return () => window.clearTimeout(t);
  }, [w]);

  if (!w) return null;
  const first = w.name.trim().split(" ")[0];
  return (
    <>
      {party && <Fireworks />}
      <div className="fixed inset-x-3 top-20 z-[70] mx-auto max-w-md" role="status" aria-live="polite">
        <div className="flex items-start gap-3 rounded-card border border-emerald-100 bg-white p-4 shadow-lift">
          <span className="grid size-11 shrink-0 place-items-center rounded-full bg-emerald-700 text-white">
            <PartyPopper className="size-6" aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-lg font-extrabold text-navy-800">
              {w.kind === "register" ? `Welcome to ESOKONI${first ? `, ${first}` : ""}!` : `Welcome back${first ? `, ${first}` : ""}!`} 🎉
            </p>
            <p className="mt-1 text-sm text-muted">
              {w.kind === "register"
                ? "Your account is ready. Buy, sell and connect across Uganda."
                : "Good to see you again. Your saved adverts and messages are waiting."}
            </p>
          </div>
          <button type="button" onClick={() => setW(null)} aria-label="Close" className="grid size-8 place-items-center rounded-full text-muted hover:bg-surface">
            <X className="size-4" />
          </button>
        </div>
      </div>
    </>
  );
}

/** Fireworks for a new account and for the first sign-in of the day; later sign-ins get the card only. */
function firstToday(kind: Welcome["kind"]): boolean {
  if (kind === "register") return true;
  try {
    const today = new Date().toDateString();
    if (localStorage.getItem("esokoni:fireworks-day") === today) return false;
    localStorage.setItem("esokoni:fireworks-day", today);
  } catch {
    /* storage blocked: celebrate anyway */
  }
  return true;
}
