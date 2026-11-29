"use client";

import { RefreshCw } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";

import { Mark } from "@/components/brand/Logo";

/** Shown if a page breaks unexpectedly. The visitor can try again without losing their place. */
export default function PageError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <div className="mx-auto flex min-h-[60dvh] max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
      <Mark className="size-16" />
      <h1 className="text-2xl font-extrabold text-navy-800">Something went wrong</h1>
      <p className="text-muted">This page did not load properly. It is usually a weak connection - please try again.</p>
      <div className="flex gap-2">
        <button
          suppressHydrationWarning
          type="button"
          onClick={reset}
          className="inline-flex h-11 items-center gap-2 rounded-control bg-emerald-700 px-5 font-semibold text-white hover:bg-emerald-800"
        >
          <RefreshCw className="size-4" aria-hidden="true" /> Try again
        </button>
        <Link href="/" className="inline-flex h-11 items-center rounded-control border border-navy-200 px-5 font-semibold text-navy-800 hover:bg-navy-50">
          Homepage
        </Link>
      </div>
      {error.digest && <p className="text-xs text-muted">Reference: {error.digest}</p>}
    </div>
  );
}
