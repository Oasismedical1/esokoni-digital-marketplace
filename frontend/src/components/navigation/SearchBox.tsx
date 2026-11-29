"use client";

import { Search } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { cn } from "@/lib/cn";
import { readPlace } from "@/lib/location";
import { startNavigation } from "@/components/layout/NavigationLoader";

import { LocationPicker } from "./LocationPicker";

type Cat = { slug: string; name: string };

/**
 * Search used in the header (compact) and the homepage hero (large, with category and location).
 * It reads the address bar, so pages must wrap it in <Suspense> (see SearchBoxSlot).
 */
export function SearchBox({
  size = "md",
  categories,
  placeholder = "What are you looking for?",
  className,
  showPlace = false,
}: {
  size?: "md" | "lg";
  categories?: Cat[];
  placeholder?: string;
  className?: string;
  showPlace?: boolean;
}) {
  const router = useRouter();
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [category, setCategory] = useState(params.get("category") ?? "");

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const out = new URLSearchParams();
    if (q.trim()) out.set("q", q.trim());
    if (category) out.set("category", category);
    const place = readPlace();
    if (place) out.set("district", place.slug);
    startNavigation();
    router.push(`/search${out.toString() ? `?${out}` : ""}`);
  }

  const big = size === "lg";
  return (
    <form
      role="search"
      onSubmit={submit}
      className={cn(
        "w-full gap-2",
        // big hero search: words get the most room; on tablets the words take a full row
        big ? "grid sm:grid-cols-2 lg:grid-cols-[minmax(16rem,2fr)_minmax(10rem,1fr)_minmax(10rem,1fr)_auto]" : "flex flex-col sm:flex-row",
        className,
      )}
    >
      <label className={cn("relative min-w-0", big ? "sm:col-span-2 lg:col-span-1" : "flex-1")}>
        <span className="sr-only">Search adverts</span>
        <Search className={cn("pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted", big ? "size-5" : "size-4")} aria-hidden="true" />
        <input suppressHydrationWarning
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={placeholder}
          enterKeyHint="search"
          className={cn(
            "w-full rounded-control border border-line bg-white text-ink placeholder:text-muted/80 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-100",
            big ? "h-14 pl-11 pr-4 text-base" : "h-10 pl-10 pr-3 text-sm",
          )}
        />
      </label>
      {categories && categories.length > 0 && (
        <label className="relative">
          <span className="sr-only">Category</span>
          <select suppressHydrationWarning
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className={cn(
              "w-full appearance-none rounded-control border border-line bg-white px-3.5 pr-8 font-medium text-navy-800 focus:border-emerald-500 focus:outline-none",
              !big && "sm:w-52",
              big ? "h-14 text-base" : "h-10 text-sm",
            )}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {showPlace && <PlaceSlot big={big} />}
      <button suppressHydrationWarning
        type="submit"
        className={cn(
          "inline-flex items-center justify-center gap-2 rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800",
          big ? "h-14 px-7 text-base sm:col-span-2 lg:col-span-1" : "h-10 px-4 text-sm",
        )}
      >
        <Search className="size-4" aria-hidden="true" />
        Search
      </button>
    </form>
  );
}


function PlaceSlot({ big }: { big: boolean }) {
  return <LocationPicker className={big ? "w-full [&_select]:h-14 [&_select]:w-full [&_select]:max-w-none" : ""} />;
}

type SlotProps = Parameters<typeof SearchBox>[0];

/** SearchBox inside the <Suspense> that Next.js needs for useSearchParams on static pages. */
export function SearchBoxSlot(props: SlotProps) {
  return (
    <Suspense fallback={<div className={cn("w-full rounded-control bg-white/80", props.size === "lg" ? "h-14" : "h-10")} />}>
      <SearchBox {...props} />
    </Suspense>
  );
}
