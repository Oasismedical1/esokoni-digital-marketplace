"use client";

import { ChevronLeft, ChevronRight, Expand, X } from "lucide-react";
import Image from "next/image";
import { useCallback, useEffect, useState } from "react";

import { cn } from "@/lib/cn";
import type { ListingPhoto } from "@/types/api";

/** Photo gallery: arrows, thumbnails, swipe on phones, full-screen view with zoom. */
export function Gallery({ photos, title }: { photos: ListingPhoto[]; title: string }) {
  const [i, setI] = useState(0);
  const [full, setFull] = useState(false);
  const [zoom, setZoom] = useState(false);
  const [touchX, setTouchX] = useState<number | null>(null);
  const n = photos.length;
  const go = useCallback((d: number) => { setZoom(false); setI((x) => (x + d + n) % n); }, [n]);

  useEffect(() => {
    if (!full) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setFull(false);
      if (e.key === "ArrowRight") go(1);
      if (e.key === "ArrowLeft") go(-1);
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [full, go]);

  if (!n) {
    return <div className="grid aspect-[4/3] lg:aspect-auto lg:h-[min(34rem,65vh)] place-items-center rounded-card bg-navy-50 text-muted">No photos</div>;
  }
  const photo = photos[i];
  const swipe = {
    onTouchStart: (e: React.TouchEvent) => setTouchX(e.touches[0].clientX),
    onTouchEnd: (e: React.TouchEvent) => {
      if (touchX === null) return;
      const dx = e.changedTouches[0].clientX - touchX;
      if (Math.abs(dx) > 40) go(dx < 0 ? 1 : -1);
      setTouchX(null);
    },
  };
  const arrow = "absolute top-1/2 grid size-10 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-navy-800 shadow-card hover:bg-white";

  return (
    <div className="space-y-2">
      <div className="relative aspect-[4/3] overflow-hidden rounded-card bg-navy-950 lg:aspect-auto lg:h-[min(34rem,65vh)]" {...swipe}>
        {/* The same photo, blurred, fills the sides so odd-shaped photos never sit in black bars. */}
        <Image src={photo.thumbnail || photo.image} alt="" aria-hidden="true" fill sizes="20vw" className="scale-125 object-cover opacity-70 blur-2xl" />
        <Image src={photo.image} alt={photo.caption || `${title} - photo ${i + 1}`} fill priority sizes="(max-width: 1024px) 100vw, 60vw" className="object-contain" />
        <button suppressHydrationWarning type="button" onClick={() => setFull(true)} aria-label="View full screen" className="absolute right-3 top-3 grid size-10 place-items-center rounded-full bg-white/90 text-navy-800 shadow-card hover:bg-white">
          <Expand className="size-5" />
        </button>
        {n > 1 && (
          <>
            <button suppressHydrationWarning type="button" onClick={() => go(-1)} aria-label="Previous photo" className={cn(arrow, "left-3")}>
              <ChevronLeft className="size-5" />
            </button>
            <button suppressHydrationWarning type="button" onClick={() => go(1)} aria-label="Next photo" className={cn(arrow, "right-3")}>
              <ChevronRight className="size-5" />
            </button>
            <span className="absolute bottom-3 left-1/2 -translate-x-1/2 rounded-full bg-navy-950/70 px-3 py-1 text-xs font-semibold text-white">
              {i + 1} / {n}
            </span>
          </>
        )}
      </div>
      {n > 1 && (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {photos.map((p, k) => (
            <button suppressHydrationWarning
              key={p.id}
              type="button"
              onClick={() => setI(k)}
              aria-label={`Show photo ${k + 1}`}
              aria-current={k === i}
              className={cn("relative size-16 shrink-0 overflow-hidden rounded-control ring-2 sm:size-20", k === i ? "ring-emerald-500" : "ring-transparent opacity-80 hover:opacity-100")}
            >
              <Image src={p.thumbnail || p.image} alt="" fill sizes="80px" className="object-cover" />
            </button>
          ))}
        </div>
      )}

      {full && (
        <div className="fixed inset-0 z-[60] flex flex-col bg-navy-950/95" role="dialog" aria-modal="true" aria-label="Photos">
          <div className="flex items-center justify-between p-3 text-white">
            <span className="text-sm">{i + 1} / {n} · {zoom ? "Tap to zoom out" : "Tap the photo to zoom"}</span>
            <button suppressHydrationWarning type="button" onClick={() => setFull(false)} aria-label="Close" className="grid size-10 place-items-center rounded-full bg-white/10 hover:bg-white/20">
              <X className="size-5" />
            </button>
          </div>
          <div className={cn("relative flex-1", zoom ? "overflow-auto" : "overflow-hidden")} {...swipe}>
            <button suppressHydrationWarning type="button" onClick={() => setZoom((z) => !z)} className={cn("relative block", zoom ? "h-[200%] w-[200%] cursor-zoom-out" : "h-full w-full cursor-zoom-in")} aria-label={zoom ? "Zoom out" : "Zoom in"}>
              <Image src={photo.image} alt={photo.caption || title} fill sizes="200vw" className="object-contain" />
            </button>
            {n > 1 && !zoom && (
              <>
                <button suppressHydrationWarning type="button" onClick={() => go(-1)} aria-label="Previous photo" className={cn(arrow, "left-3")}>
                  <ChevronLeft className="size-5" />
                </button>
                <button suppressHydrationWarning type="button" onClick={() => go(1)} aria-label="Next photo" className={cn(arrow, "right-3")}>
                  <ChevronRight className="size-5" />
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
