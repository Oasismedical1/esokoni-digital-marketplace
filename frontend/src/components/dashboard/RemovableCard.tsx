"use client";

import { X } from "lucide-react";

import { ListingCard } from "@/components/listings/ListingCard";
import type { ListingCard as Card } from "@/types/api";

/** An advert card with a "remove from this list" button, greyed out when the advert has ended. */
export function RemovableCard({ item, available = true, onRemove, label }: { item: Card; available?: boolean; onRemove: () => void; label: string }) {
  return (
    <div className="relative">
      <div className={available ? "" : "pointer-events-none opacity-50 grayscale"}>
        <ListingCard item={item} />
      </div>
      {!available && (
        <span className="absolute left-2 top-2 rounded-full bg-navy-800 px-2.5 py-1 text-xs font-semibold text-white">No longer available</span>
      )}
      <button
        type="button"
        onClick={onRemove}
        aria-label={`${label}: ${item.title}`}
        title={label}
        className="absolute bottom-2 right-2 grid size-8 place-items-center rounded-full bg-white text-navy-800 shadow-card ring-1 ring-line hover:bg-danger-soft hover:text-danger"
      >
        <X className="size-4" />
      </button>
    </div>
  );
}
