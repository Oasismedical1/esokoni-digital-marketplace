import { BadgeCheck, CalendarDays, Eye, Hash, MapPin, Store, Zap } from "lucide-react";
import Link from "next/link";

import { Badge, Card } from "@/components/ui";
import { routes } from "@/lib/routes";
import type { ListingDetail } from "@/types/api";
import { formatMoney, timeAgo } from "@/utils/format";

function price(l: ListingDetail) {
  if (l.price === null || ["on_request", "contact"].includes(l.price_type)) return l.price_label || "Price on request";
  return formatMoney(l.price, l.currency);
}

/** Title, price and key facts: the top of the advert. */
export function Summary({ listing: l }: { listing: ListingDetail }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-1.5">
        {l.badges.includes("featured") && <Badge tone="gold">Featured</Badge>}
        {l.badges.includes("urgent") && (
          <Badge tone="danger" icon={<Zap className="size-3" />}>Urgent</Badge>
        )}
        <Badge tone="navy">{l.listing_type_display}</Badge>
        {l.condition_display && !["", "not_applicable", "na", "n/a"].includes(l.condition) && <Badge>{l.condition_display}</Badge>}
        {l.seller_verified && (
          <Badge tone="emerald" icon={<BadgeCheck className="size-3" />}>Verified seller</Badge>
        )}
      </div>
      <h1 className="text-2xl font-extrabold leading-tight text-navy-800 sm:text-3xl">{l.title}</h1>
      <p className="flex flex-wrap items-baseline gap-x-3 text-3xl font-extrabold text-emerald-700">
        {price(l)}
        {l.negotiable && <span className="text-sm font-semibold text-muted">Negotiable</span>}
        {l.price_type && !["fixed", "negotiable", "on_request", "contact"].includes(l.price_type) && l.price_label && (
          <span className="text-sm font-semibold text-muted">{l.price_label}</span>
        )}
      </p>
      <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-muted">
        <li className="flex items-center gap-1.5">
          <MapPin className="size-4" aria-hidden="true" />
          {l.location_text || l.location}
        </li>
        {l.published_at && (
          <li className="flex items-center gap-1.5">
            <CalendarDays className="size-4" aria-hidden="true" />
            Posted {timeAgo(l.published_at)}
          </li>
        )}
        <li className="flex items-center gap-1.5">
          <Eye className="size-4" aria-hidden="true" />
          {l.views_count.toLocaleString("en-UG")} views
        </li>
        <li className="flex items-center gap-1.5">
          <Hash className="size-4" aria-hidden="true" />
          {l.public_reference}
        </li>
      </ul>
    </div>
  );
}

export function SellerCard({ listing: l }: { listing: ListingDetail }) {
  const s = l.seller;
  const since = new Date(s.member_since).toLocaleDateString("en-UG", { month: "long", year: "numeric" });
  const initial = (l.business?.name || s.name || "?").trim().charAt(0).toUpperCase();
  return (
    <Card className="p-5">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">Seller</h2>
      <div className="mt-3 flex items-center gap-3">
        {l.business?.logo ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={l.business.logo} alt="" className="size-12 rounded-full object-cover ring-1 ring-line" />
        ) : (
          <span className="grid size-12 place-items-center rounded-full bg-navy-800 text-lg font-bold text-white">{initial}</span>
        )}
        <div className="min-w-0">
          <p className="flex items-center gap-1 truncate font-bold text-navy-800">
            {s.name}
            {l.seller_verified && <BadgeCheck className="size-4 shrink-0 text-emerald-700" aria-label="Verified" />}
          </p>
          <p className="text-xs text-muted">
            {l.advertiser_role_display ? `${l.advertiser_role_display} · ` : ""}On ESOKONI since {since}
          </p>
        </div>
      </div>
      <ul className="mt-3 space-y-1 text-sm">
        {s.rating && s.rating.count > 0 && (
          <li className="font-semibold text-navy-800">
            <span className="text-gold-600" aria-hidden="true">★</span> {s.rating.average.toFixed(1)} from {s.rating.count} buyer{s.rating.count === 1 ? "" : "s"} who ordered
          </li>
        )}
        <li className={s.phone_verified ? "text-emerald-700" : "text-muted"}>
          {s.phone_verified ? "✓ Phone number verified" : "Phone number not yet verified"}
        </li>
      </ul>
      {l.business && (
        <Link href={routes.business(l.business.slug)} className="mt-3 flex items-center gap-2 rounded-control bg-surface px-3 py-2 text-sm font-semibold text-navy-800 hover:bg-navy-50">
          <Store className="size-4" aria-hidden="true" />
          {l.business.name}
          {l.business.verified && <BadgeCheck className="size-4 text-emerald-700" aria-label="Verified business" />}
        </Link>
      )}
      <Link href={routes.seller(s.public_id)} className="mt-3 inline-flex text-sm font-semibold text-emerald-700 hover:underline">
        See all adverts from this seller
      </Link>
    </Card>
  );
}

export function Specifications({ listing: l }: { listing: ListingDetail }) {
  const rows = [
    ...l.specifications.filter((s) => s.value !== "" && s.value !== null).map((s) => [s.label, s.value] as const),
    ...(l.quantity && l.quantity > 1 ? ([["Quantity available", String(l.quantity)]] as const) : []),
  ];
  if (!rows.length) return null;
  return (
    <section aria-labelledby="specs-h">
      <h2 id="specs-h" className="text-lg font-bold text-navy-800">Details</h2>
      <dl className="mt-3 grid overflow-hidden rounded-card border border-line sm:grid-cols-2">
        {rows.map(([k, v]) => (
          <div key={k} className="-mb-px flex justify-between gap-4 border-b border-line bg-white px-4 py-2.5 text-sm sm:odd:border-r">
            <dt className="text-muted">{k}</dt>
            <dd className="text-right font-semibold text-navy-800">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function Description({ listing: l }: { listing: ListingDetail }) {
  return (
    <section aria-labelledby="desc-h">
      <h2 id="desc-h" className="text-lg font-bold text-navy-800">Description</h2>
      <div className="mt-3 whitespace-pre-line break-words leading-relaxed text-ink">{l.description}</div>
      {l.disclaimer && <p className="mt-4 rounded-control bg-surface p-3 text-xs text-muted">{l.disclaimer}</p>}
    </section>
  );
}
