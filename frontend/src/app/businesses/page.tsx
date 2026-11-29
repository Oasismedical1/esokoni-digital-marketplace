import { BadgeCheck, MapPin, Search, Store } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { BUSINESS_TYPES, type Business } from "@/components/business/types";
import { Breadcrumbs } from "@/components/search/Breadcrumbs";
import { Container, EmptyState } from "@/components/ui";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import type { Paginated } from "@/types/api";

type Props = { searchParams: Promise<Record<string, string | undefined>> };
type District = { id: number; name: string; slug: string };

export const metadata: Metadata = {
  title: "Businesses on ESOKONI",
  description: "Verified shops, dealers, agents and service providers across Uganda. See their adverts and contact them directly.",
  alternates: { canonical: "/businesses" },
};

export default async function BusinessDirectory({ searchParams }: Props) {
  const sp = await searchParams;
  const q = sp.q?.trim() ?? "";
  const params = new URLSearchParams();
  for (const k of ["q", "district", "type", "page"]) if (sp[k]) params.set(k, String(sp[k]));
  const [data, districts] = await Promise.all([
    serverFetch<Paginated<Business>>(`/businesses/${params.size ? `?${params}` : ""}`, { revalidate: 120 }).catch(() => null),
    serverFetch<District[]>("/locations/districts/", { revalidate: 3600 }).catch(() => [] as District[]),
  ]);
  const byId = new Map(districts.map((d) => [d.id, d.name]));
  const page = Number(sp.page || 1);
  const link = (p: number) => {
    const n = new URLSearchParams(params);
    n.set("page", String(p));
    return `/businesses?${n}`;
  };

  return (
    <Container className="py-6 pb-28 md:pb-12">
      <Breadcrumbs items={[{ name: "Home", href: "/" }, { name: "Businesses" }]} />
      <h1 className="mt-3 text-2xl font-extrabold text-navy-800 sm:text-3xl">Businesses on ESOKONI</h1>
      <p className="mt-1 text-muted">Shops, dealers, agents and service providers whose registration ESOKONI has checked.</p>

      <form className="mt-5 grid gap-2 rounded-card border border-line bg-white p-3 shadow-card sm:grid-cols-[1fr_12rem_12rem_auto]" action="/businesses">
        <label className="relative">
          <span className="sr-only">Business name</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden="true" />
          <input suppressHydrationWarning name="q" defaultValue={q} placeholder="Business name or what they sell" className="h-11 w-full rounded-control border border-line pl-9 pr-3 focus:border-emerald-500 focus:outline-none" />
        </label>
        <select suppressHydrationWarning name="district" defaultValue={sp.district ?? ""} aria-label="District" className="h-11 rounded-control border border-line bg-white px-3">
          <option value="">All districts</option>
          {districts.map((d) => (
            <option key={d.id} value={d.slug}>{d.name}</option>
          ))}
        </select>
        <select suppressHydrationWarning name="type" defaultValue={sp.type ?? ""} aria-label="Type of business" className="h-11 rounded-control border border-line bg-white px-3">
          <option value="">All types</option>
          {BUSINESS_TYPES.map(([v, l]) => (
            <option key={v} value={v}>{l}</option>
          ))}
        </select>
        <button suppressHydrationWarning type="submit" className="h-11 rounded-control bg-emerald-700 px-5 font-semibold text-white hover:bg-emerald-800">Search</button>
      </form>

      {!data || data.results.length === 0 ? (
        <div className="mt-8">
          <EmptyState title="No businesses found" text="Try another name or district." />
        </div>
      ) : (
        <>
          <p className="mt-6 text-sm text-muted">{data.count.toLocaleString("en-UG")} businesses</p>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data.results.map((b) => (
              <li key={b.id}>
                <Link href={routes.business(b.slug)} className="flex h-full gap-3 rounded-card border border-line bg-white p-4 shadow-card transition hover:border-emerald-600">
                  {b.logo ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={b.logo} alt="" className="size-14 shrink-0 rounded-control object-cover ring-1 ring-line" />
                  ) : (
                    <span className="grid size-14 shrink-0 place-items-center rounded-control bg-navy-800 text-white">
                      <Store className="size-6" aria-hidden="true" />
                    </span>
                  )}
                  <span className="min-w-0">
                    <span className="flex items-center gap-1 font-bold text-navy-800">
                      <span className="truncate">{b.name}</span>
                      {b.verified && <BadgeCheck className="size-4 shrink-0 text-emerald-700" aria-label="Verified" />}
                    </span>
                    <span className="block text-sm text-muted">{b.business_type_display}</span>
                    <span className="mt-1 flex flex-wrap gap-x-3 text-xs text-muted">
                      {b.district && (
                        <span className="inline-flex items-center gap-1"><MapPin className="size-3" aria-hidden="true" /> {byId.get(b.district)}</span>
                      )}
                      <span>{b.listings_count} adverts</span>
                      {b.is_spotlight && <span className="font-semibold text-gold-700">Spotlight</span>}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          {(data.next || page > 1) && (
            <nav className="mt-6 flex justify-center gap-2" aria-label="Pages">
              {page > 1 && <Link href={link(page - 1)} className="rounded-control border border-line px-4 py-2 font-semibold">Previous</Link>}
              {data.next && <Link href={link(page + 1)} className="rounded-control border border-line px-4 py-2 font-semibold">Next</Link>}
            </nav>
          )}
        </>
      )}
    </Container>
  );
}
