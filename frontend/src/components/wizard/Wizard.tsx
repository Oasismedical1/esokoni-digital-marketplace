"use client";

import { ArrowLeft, ChevronRight, WandSparkles, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";

import { AUDIENCES, suggestedFor, TOPICS, type Audience, type Topic } from "./topics";

/**
 * The ESOKONI Wizard: a floating help button on every page. Tapping it opens a small card with
 * step-by-step answers for visitors, sellers and businesses, without leaving the page.
 */
export function Wizard() {
  const { user } = useSession();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const defaultAudience: Audience = !user ? "visitor" : user.account_type === "business" ? "business" : "seller";
  const [audience, setAudience] = useState<Audience | null>(null);
  const [topic, setTopic] = useState<Topic | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  const current = audience ?? defaultAudience;

  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", esc);
    panel.current?.focus();
    return () => document.removeEventListener("keydown", esc);
  }, [open]);

  useEffect(() => setTopic(null), [path]);

  const all = Object.values(TOPICS).flat();
  const suggested = suggestedFor(path)
    .map((id) => all.find((t) => t.id === id))
    .filter((t): t is Topic => Boolean(t));
  const onListing = path.startsWith("/listings/");
  // In a chat the reply box sits at the bottom of the screen: keep the Wizard out of its way.
  if (path.startsWith("/messages")) return null;
  // Phones: stay above the tab bar (and the advert's contact bar on advert pages).
  const lift = onListing ? "bottom-[calc(8.5rem+env(safe-area-inset-bottom))]" : "bottom-[calc(5rem+env(safe-area-inset-bottom))]";
  const name = user?.first_name;

  return (
    <>
      {open && (
        <div
          ref={panel}
          tabIndex={-1}
          role="dialog"
          aria-label="ESOKONI Wizard"
          className={cn(
            "fixed inset-x-3 z-50 flex max-h-[70dvh] flex-col overflow-hidden rounded-card border border-line bg-white shadow-lift outline-none md:inset-x-auto md:bottom-24 md:right-6 md:w-96",
            onListing ? "bottom-[calc(12.5rem+env(safe-area-inset-bottom))]" : "bottom-[calc(9rem+env(safe-area-inset-bottom))]",
          )}
        >
          <header className="flex items-start gap-3 bg-navy-800 px-4 py-3 text-white">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-emerald-600">
              <WandSparkles className="size-5" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="font-bold">ESOKONI Wizard</p>
              <p className="text-xs text-white/75">Guided help, step by step</p>
            </div>
            <button suppressHydrationWarning type="button" onClick={() => setOpen(false)} aria-label="Close the Wizard" className="grid size-8 place-items-center rounded-full hover:bg-white/10">
              <X className="size-5" />
            </button>
          </header>

          <div className="overflow-y-auto p-4">
            {topic ? (
              <div>
                <button suppressHydrationWarning type="button" onClick={() => setTopic(null)} className="mb-3 inline-flex items-center gap-1 text-sm font-semibold text-navy-800 hover:underline">
                  <ArrowLeft className="size-4" aria-hidden="true" />
                  All topics
                </button>
                <h2 className="text-lg font-bold text-navy-800">{topic.title}</h2>
                <ol className="mt-3 space-y-3">
                  {topic.steps.map((s, i) => (
                    <li key={i} className="flex gap-3 text-sm">
                      <span className="grid size-6 shrink-0 place-items-center rounded-full bg-emerald-50 text-xs font-bold text-emerald-700">{i + 1}</span>
                      <span className="pt-0.5">{s}</span>
                    </li>
                  ))}
                </ol>
                {topic.link && (
                  <Link
                    href={topic.link.href}
                    onClick={() => setOpen(false)}
                    className="mt-4 flex h-11 items-center justify-center rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800"
                  >
                    {topic.link.label}
                  </Link>
                )}
              </div>
            ) : (
              <>
                <p className="text-sm">
                  {name ? `Hello ${name}! ` : "Hello! "}
                  What would you like help with?
                </p>
                {suggested.length > 0 && (
                  <div className="mt-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">On this page</p>
                    <TopicList items={suggested} onPick={setTopic} highlight />
                  </div>
                )}
                <div role="tablist" className="mt-4 flex gap-1 rounded-control bg-surface p-1 text-sm font-semibold">
                  {AUDIENCES.map((a) => (
                    <button suppressHydrationWarning
                      key={a.id}
                      type="button"
                      role="tab"
                      aria-selected={current === a.id}
                      onClick={() => setAudience(a.id)}
                      className={cn("flex-1 rounded-[8px] py-1.5", current === a.id ? "bg-white text-navy-800 shadow-card" : "text-muted")}
                    >
                      {a.label}
                    </button>
                  ))}
                </div>
                <TopicList items={TOPICS[current]} onPick={setTopic} />
                <p className="mt-4 text-xs text-muted">
                  Still stuck?{" "}
                  <Link href="/pages/help" onClick={() => setOpen(false)} className="font-semibold text-emerald-700 hover:underline">Help & FAQ</Link> or{" "}
                  <Link href="/pages/contact" onClick={() => setOpen(false)} className="font-semibold text-emerald-700 hover:underline">contact us</Link>.
                </p>
              </>
            )}
          </div>
        </div>
      )}

      <button suppressHydrationWarning
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={open ? "Close the ESOKONI Wizard" : "Open the ESOKONI Wizard for help"}
        className={cn(
          "fixed right-4 z-40 flex h-12 items-center gap-2 rounded-full bg-navy-800 pl-3 pr-3 text-white shadow-lift ring-2 ring-white transition hover:bg-navy-700 md:bottom-6 md:right-6 md:pr-4",
          lift,
        )}
      >
        <span className="grid size-8 place-items-center rounded-full bg-emerald-600">
          {open ? <X className="size-4" aria-hidden="true" /> : <WandSparkles className="size-4" aria-hidden="true" />}
        </span>
        <span className="hidden text-sm font-semibold md:inline">Need help?</span>
      </button>
    </>
  );
}

function TopicList({ items, onPick, highlight = false }: { items: Topic[]; onPick: (t: Topic) => void; highlight?: boolean }) {
  return (
    <ul className="mt-2 divide-y divide-line overflow-hidden rounded-control border border-line">
      {items.map((t) => (
        <li key={t.id}>
          <button suppressHydrationWarning type="button" onClick={() => onPick(t)} className={cn("flex w-full items-center justify-between gap-2 px-3 py-2.5 text-left text-sm hover:bg-navy-50", highlight && "bg-gold-50")}>
            <span className="font-medium text-navy-800">{t.title}</span>
            <ChevronRight className="size-4 shrink-0 text-muted" aria-hidden="true" />
          </button>
        </li>
      ))}
    </ul>
  );
}
