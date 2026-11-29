"use client";

import { X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import type { Banner } from "@/types/api";

/** Thin notice bar from staff (Stage 8B "site_notice"). Closing it hides that notice in this browser. */
export function AnnouncementBar({ notice }: { notice: Banner | null }) {
  const [hidden, setHidden] = useState(true);
  const key = notice ? `esokoni:notice:${notice.id}` : "";
  useEffect(() => {
    if (!notice) return;
    let closed = false;
    try {
      closed = window.localStorage.getItem(key) === "1";
    } catch {
      /* storage blocked: show it */
    }
    setHidden(closed);
  }, [notice, key]);
  if (!notice || hidden) return null;
  const close = () => {
    try {
      window.localStorage.setItem(key, "1");
    } catch {
      /* ignore */
    }
    setHidden(true);
  };
  return (
    <div className="bg-gold-500 text-navy-900">
      <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-2 text-sm sm:px-6 lg:px-8">
        <p className="flex-1 font-medium">
          {notice.title}
          {notice.subtitle && <span className="font-normal"> · {notice.subtitle}</span>}
          {notice.link && (
            <Link href={notice.link} className="ml-2 font-semibold underline">
              {notice.button_label || "Learn more"}
            </Link>
          )}
        </p>
        <button suppressHydrationWarning type="button" onClick={close} aria-label="Close notice" className="grid size-7 place-items-center rounded-full hover:bg-black/10">
          <X className="size-4" />
        </button>
      </div>
    </div>
  );
}
