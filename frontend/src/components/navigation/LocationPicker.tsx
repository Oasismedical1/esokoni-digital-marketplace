"use client";

import { MapPin } from "lucide-react";

import { useDistricts } from "@/hooks/useDistricts";
import { cn } from "@/lib/cn";
import { usePlace } from "@/lib/location";

/** "All Uganda" or one district; used by the header and the hero search. */
export function LocationPicker({ className, compact = false }: { className?: string; compact?: boolean }) {
  const { data: districts = [] } = useDistricts();
  const [place, setPlace] = usePlace();
  return (
    <label className={cn("relative inline-flex items-center", className)}>
      <span className="sr-only">Location</span>
      <MapPin className="pointer-events-none absolute left-3 size-4 text-emerald-700" aria-hidden="true" />
      <select suppressHydrationWarning
        value={place?.slug ?? ""}
        onChange={(e) => {
          const d = districts.find((x) => x.slug === e.target.value);
          setPlace(d ? { slug: d.slug, name: d.name } : null);
        }}
        className={cn(
          "h-10 appearance-none rounded-control border border-line bg-white pl-9 pr-7 text-sm font-medium text-navy-800 hover:border-navy-200 focus:border-emerald-500 focus:outline-none",
          compact ? "max-w-36" : "max-w-48",
        )}
      >
        <option value="">All Uganda</option>
        {districts.map((d) => (
          <option key={d.id} value={d.slug}>
            {d.name}
          </option>
        ))}
      </select>
    </label>
  );
}
