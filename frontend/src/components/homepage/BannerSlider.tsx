"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

import { cn } from "@/lib/cn";
import { track } from "@/lib/insights";
import type { Banner } from "@/types/api";

/** Staff-managed banners (Stage 8B). Changes every 6 seconds; pauses while the mouse is over it. */
export function BannerSlider({ banners, className, wide = false }: { banners: Banner[]; className?: string; wide?: boolean }) {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    if (banners.length < 2 || paused) return;
    const t = window.setInterval(() => setI((n) => (n + 1) % banners.length), 6000);
    return () => window.clearInterval(t);
  }, [banners.length, paused]);
  const current = banners.length ? banners[i % banners.length] : null;
  useEffect(() => {
    if (current) track({ type: "banner_impression", banner: current.id });
  }, [current]);
  if (!current) return null;
  const b = current;
  const inner = (
    <div className={cn("relative overflow-hidden rounded-card bg-navy-700 shadow-lift", wide ? "aspect-[3/1] min-h-40" : "aspect-[4/3]")}>
      {b.image && <Image src={b.image} alt={b.title} fill sizes={wide ? "100vw" : "(max-width: 1024px) 100vw, 40vw"} className="object-cover" />}
      <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-navy-950/85 to-transparent p-5">
        <p className="text-lg font-bold text-white">{b.title}</p>
        {b.subtitle && <p className="text-sm text-navy-100">{b.subtitle}</p>}
        {b.button_label && <span className="mt-2 inline-block rounded-control bg-gold-500 px-3 py-1.5 text-sm font-semibold text-navy-900">{b.button_label}</span>}
      </div>
    </div>
  );
  return (
    <div className={cn("space-y-3", className)} onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      {b.link ? (
        <Link href={b.link} onClick={() => track({ type: "banner_click", banner: b.id })}>
          {inner}
        </Link>
      ) : (
        inner
      )}
      {banners.length > 1 && (
        <div className="flex justify-center gap-2">
          {banners.map((x, n) => (
            <button suppressHydrationWarning
              key={x.id}
              type="button"
              onClick={() => setI(n)}
              aria-label={`Show banner ${n + 1}`}
              aria-current={n === i % banners.length}
              className={cn("h-2 rounded-full transition-all", n === i % banners.length ? "w-6 bg-gold-400" : "w-2 bg-white/40")}
            />
          ))}
        </div>
      )}
    </div>
  );
}
