"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";

const START = "esokoni:navigation-start";

/** Call before router.push(...) so the loader shows for code-driven page changes too. */
export function startNavigation() {
  window.dispatchEvent(new Event(START));
}

/**
 * While the next page is being prepared, the current page stays on screen and the ESOKONI logo
 * with its spinner floats over it. Quick page changes (under 0.15 s) show nothing.
 */
export function NavigationLoader() {
  const path = usePathname();
  const params = useSearchParams();
  const [visible, setVisible] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const safety = useRef<number | undefined>(undefined);

  // the new page has arrived
  useEffect(() => {
    window.clearTimeout(timer.current ?? undefined);
    window.clearTimeout(safety.current ?? undefined);
    setVisible(false);
  }, [path, params]);

  useEffect(() => {
    const begin = () => {
      window.clearTimeout(timer.current ?? undefined);
      window.clearTimeout(safety.current ?? undefined);
      timer.current = window.setTimeout(() => setVisible(true), 150);
      safety.current = window.setTimeout(() => setVisible(false), 15000); // never stuck on screen
    };
    const onClick = (e: MouseEvent) => {
      // Runs before Next.js handles the click (Next.js cancels the browser's own navigation).
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as HTMLElement | null)?.closest("a");
      if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
      const href = a.getAttribute("href");
      if (!href || href.startsWith("#") || href.startsWith("mailto:") || href.startsWith("tel:")) return;
      const url = new URL(a.href, window.location.href);
      if (url.origin !== window.location.origin || url.pathname.startsWith("/api/")) return;
      if (url.pathname === window.location.pathname && url.search === window.location.search) return; // same page
      begin();
    };
    document.addEventListener("click", onClick, true);
    window.addEventListener(START, begin);
    window.addEventListener("popstate", begin);
    return () => {
      document.removeEventListener("click", onClick, true);
      window.removeEventListener(START, begin);
      window.removeEventListener("popstate", begin);
    };
  }, []);

  if (!visible) return null;
  return (
    <div className="fixed inset-0 z-[80] grid place-items-center bg-white/40 backdrop-blur-[1px]" aria-busy="true">
      <BrandLoader showLabel={false} label="Opening the page" />
    </div>
  );
}
