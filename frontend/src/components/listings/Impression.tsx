"use client";

import { useEffect, useRef } from "react";

import { track } from "@/lib/insights";

/** Counts the advert card as "seen" once half of it has been on screen for a moment. */
export function Impression({ reference }: { reference: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current?.parentElement;
    if (!el || typeof IntersectionObserver === "undefined") return;
    let t: number | undefined;
    const io = new IntersectionObserver(
      ([entry]) => {
        window.clearTimeout(t);
        if (entry.isIntersecting) {
          t = window.setTimeout(() => {
            track({ type: "impression", ref: reference });
            io.disconnect();
          }, 600);
        }
      },
      { threshold: 0.5 },
    );
    io.observe(el);
    return () => {
      window.clearTimeout(t);
      io.disconnect();
    };
  }, [reference]);
  return <span ref={ref} hidden />;
}
