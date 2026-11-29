import { BadgeCheck, CalendarDays, MapPin, MessageSquareText, Store } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { ReportButton } from "@/components/listing-detail/Actions";
import { ListingGrid } from "@/components/listings/ListingCard";
import { Container, EmptyState } from "@/components/ui";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import type { ListingCard } from "@/types/api";

type Props = { params: Promise<{ publicId: string }> };
type Seller = {
  id: number;
  public_id: string;
  name: string;
  account_type: string;
  bio: string;
  avatar: string | null;
  location: string;
  areas_of_operation: string;
  phone_verified: boolean;
  identity_verified: boolean;
  member_since: string;
  live_listings: number;
  businesses: { id: number; name: string; slug: string }[];
  response_rate: number | null;
};

const getSeller = cache(async (id: string) =>
  /^[0-9a-f-]{32,36}$/i.test(id) ? serverFetch<Seller>(`/sellers/${id}/`, { revalidate: 120 }).catch(() => null) : null,
);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { publicId } = await params;
  const s = await getSeller(publicId);
  if (!s) return { title: "Seller not found", robots: { index: false } };
  return {
    title: `${s.name} - adverts on ESOKONI`,
    description: `${s.live_listings} live adverts from ${s.name}${s.location ? ` in ${s.location}` : ""}.`,
    alternates: { canonical: routes.seller(s.public_id) },
  };
}

export default async function SellerPage({ params }: Props) {
  const { publicId } = await params;
  const s = await getSeller(publicId);
  if (!s) notFound();
  const items = await serverFetch<ListingCard[]>(`/sellers/${s.public_id}/listings/`, { revalidate: 120 }).catch(() => [] as ListingCard[]);
  const since = new Date(s.member_since).toLocaleDateString("en-UG", { month: "long", year: "numeric" });

  return (
    <Container className="py-8 pb-28 md:pb-12">
      <div className="flex flex-wrap items-center gap-5 rounded-card border border-line bg-white p-5 shadow-card sm:p-6">
        {s.avatar ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={s.avatar} alt="" className="size-20 rounded-full object-cover ring-2 ring-line sm:size-24" />
        ) : (
          <span className="grid size-20 place-items-center rounded-full bg-navy-800 text-3xl font-bold text-white sm:size-24">{s.name.charAt(0).toUpperCase()}</span>
        )}
        <div className="min-w-0 flex-1">
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-navy-800">
            {s.name}
            {(s.identity_verified || s.phone_verified) && <BadgeCheck className="size-6 text-emerald-700" aria-label="Verified" />}
          </h1>
          <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
            {s.location && <li className="inline-flex items-center gap-1"><MapPin className="size-4" aria-hidden="true" /> {s.location}</li>}
            <li className="inline-flex items-center gap-1"><CalendarDays className="size-4" aria-hidden="true" /> On ESOKONI since {since}</li>
            {s.response_rate !== null && <li className="inline-flex items-center gap-1"><MessageSquareText className="size-4" aria-hidden="true" /> Replies to {s.response_rate}% of enquiries</li>}
          </ul>
          <ul className="mt-2 flex flex-wrap gap-2 text-xs font-semibold">
            {s.identity_verified && <li className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-800">Identity checked</li>}
            {s.phone_verified && <li className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-800">Phone verified</li>}
          </ul>
        </div>
      </div>

      {(s.bio || s.areas_of_operation || s.businesses.length > 0) && (
        <div className="mt-5 grid gap-5 md:grid-cols-[minmax(0,1fr)_18rem]">
          <div>
            {s.bio && <p className="whitespace-pre-line leading-relaxed text-ink">{s.bio}</p>}
            {s.areas_of_operation && <p className="mt-2 text-sm text-muted">Works in: {s.areas_of_operation}</p>}
          </div>
          {s.businesses.length > 0 && (
            <ul className="space-y-2">
              {s.businesses.map((b) => (
                <li key={b.id}>
                  <Link href={routes.business(b.slug)} className="flex items-center gap-2 rounded-control border border-line bg-white px-3 py-2 font-semibold text-navy-800 hover:bg-navy-50">
                    <Store className="size-4 text-emerald-700" aria-hidden="true" /> {b.name}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <section className="mt-8">
        <h2 className="mb-4 text-xl font-bold text-navy-800">Adverts ({items.length})</h2>
        {items.length ? <ListingGrid items={items} /> : <EmptyState title="No live adverts right now" />}
      </section>
      <div className="mt-8">
        <ReportButton reference={String(s.id)} targetType="user" label="Report this seller" />
      </div>
    </Container>
  );
}
