"use client";

import { MessageCircle, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/cn";

import { ContactPanel } from "./ContactPanel";

/**
 * Phones: the price bar at the bottom opens the contact form as a card that slides up over the
 * page. Close it with the X, a downward swipe, the phone's back button or Escape; what was typed
 * stays there if it is opened again.
 */
export function MobileContact({ reference, title, sellerId, price }: { reference: string; title: string; sellerId: number; price: string }) {
  const [open, setOpen] = useState(false);
  const [drag, setDrag] = useState(0);
  const startY = useRef<number | null>(null);

  useEffect(() => {
    if (!open) return;
    document.body.style.overflow = "hidden";
    window.history.pushState({ esokoniSheet: true }, "");
    const onPop = () => setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("popstate", onPop);
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("popstate", onPop);
      document.removeEventListener("keydown", onKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  function close() {
    setDrag(0);
    if (window.history.state?.esokoniSheet) window.history.back(); // also closes through popstate
    else setOpen(false);
  }

  return (
    <div className="md:hidden">
      <div className="fixed inset-x-0 bottom-[calc(4rem+env(safe-area-inset-bottom))] z-30 border-t border-line bg-white/95 px-4 py-2 backdrop-blur">
        <div className="flex items-center gap-3">
          <p className="min-w-0 flex-1 truncate text-lg font-extrabold text-emerald-700">{price}</p>
          <button suppressHydrationWarning
            type="button"
            onClick={() => setOpen(true)}
            aria-haspopup="dialog"
            className="inline-flex h-11 items-center gap-2 rounded-control bg-emerald-700 px-5 font-semibold text-white hover:bg-emerald-800"
          >
            <MessageCircle className="size-4" aria-hidden="true" />
            Contact seller
          </button>
        </div>
      </div>

      {/* kept mounted so a half-written message survives closing */}
      <div className={cn("fixed inset-0 z-50", open ? "" : "pointer-events-none")} aria-hidden={!open}>
        <div onClick={close} className={cn("absolute inset-0 bg-navy-950/50 transition-opacity", open ? "opacity-100" : "opacity-0")} />
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Contact the seller"
          style={{ transform: open ? `translateY(${drag}px)` : "translateY(100%)" }}
          className={cn(
            "absolute inset-x-0 bottom-0 max-h-[88dvh] overflow-y-auto rounded-t-[20px] bg-white px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] shadow-lift",
            drag ? "" : "transition-transform duration-300",
          )}
        >
          <div
            className="sticky top-0 z-10 -mx-5 flex items-center justify-between bg-white px-5 pb-2 pt-3"
            onTouchStart={(e) => (startY.current = e.touches[0].clientY)}
            onTouchMove={(e) => startY.current !== null && setDrag(Math.max(0, e.touches[0].clientY - startY.current))}
            onTouchEnd={() => {
              startY.current = null;
              if (drag > 90) close();
              else setDrag(0);
            }}
          >
            <span className="absolute left-1/2 top-2 h-1.5 w-10 -translate-x-1/2 rounded-full bg-line" aria-hidden="true" />
            <span />
            <button suppressHydrationWarning type="button" onClick={close} aria-label="Close" className="mt-2 grid size-9 place-items-center rounded-full bg-surface text-navy-800">
              <X className="size-5" />
            </button>
          </div>
          <ContactPanel reference={reference} title={title} sellerId={sellerId} inSheet onClose={close} />
        </div>
      </div>
    </div>
  );
}
