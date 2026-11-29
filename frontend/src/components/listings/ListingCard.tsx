import { BadgeCheck, MapPin } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { Badge } from "@/components/ui";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import type { ListingCard as Card } from "@/types/api";
import { timeAgo } from "@/utils/format";
import { Impression } from "./Impression";

import { FavouriteButton } from "./FavouriteButton";

const CONDITION: Record<string, string> = {
  new: "New",
  like_new: "Like new",
  used_good: "Used",
  used_fair: "Used",
  refurbished: "Refurbished",
};

/** The one advert card used everywhere (homepage, search, categories, storefronts, dashboards). */
export function ListingCard({ item, className, priority = false }: { item: Card; className?: string; priority?: boolean }) {
  const href = routes.listing(item.public_reference, item.title);
  const condition = CONDITION[item.condition];
  return (
    <article className={cn("group relative flex flex-col overflow-hidden rounded-card border border-line bg-white shadow-card transition hover:-translate-y-0.5 hover:shadow-lift", className)}>
      <Impression reference={item.public_reference} />
      <Link href={href} className="relative block aspect-[4/3] bg-navy-50" aria-label={item.title}>
        {item.photo ? (
          <Image
            src={item.photo}
            alt={item.title}
            fill
            sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 25vw"
            className="object-cover transition duration-300 group-hover:scale-[1.03]"
            priority={priority}
          />
        ) : (
          <span className="grid h-full place-items-center text-sm text-muted">No photo</span>
        )}
        <span className="absolute left-2 top-2 flex flex-wrap gap-1">
          {item.badges.includes("featured") && <Badge tone="gold">Featured</Badge>}
          {item.badges.includes("urgent") && <Badge tone="danger">Urgent</Badge>}
        </span>
      </Link>
      <FavouriteButton reference={item.public_reference} className="absolute right-2 top-2" />
      <div className="flex flex-1 flex-col gap-1 p-3">
        <p className="text-base font-extrabold text-emerald-700 sm:text-lg">{item.price_label}</p>
        <Link href={href} className="line-clamp-2 text-sm font-semibold text-navy-800 hover:underline sm:text-[15px]">
          {item.title}
        </Link>
        {item.location && (
          <p className="flex items-center gap-1 text-xs text-muted">
            <MapPin className="size-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate">{item.location}</span>
          </p>
        )}
        <div className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 pt-1 text-xs text-muted">
          {item.seller_verified && (
            <span className="inline-flex items-center gap-0.5 font-medium text-emerald-700">
              <BadgeCheck className="size-3.5" aria-hidden="true" /> Verified
            </span>
          )}
          {condition && <span>{condition}</span>}
          {item.published_at && <span>· {timeAgo(item.published_at)}</span>}
        </div>
      </div>
    </article>
  );
}

export function ListingGrid({ items, className }: { items: Card[]; className?: string }) {
  return (
    <div className={cn("grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 lg:grid-cols-4", className)}>
      {items.map((item, i) => (
        <ListingCard key={item.public_reference} item={item} priority={i < 2} />
      ))}
    </div>
  );
}
