import { BadgeCheck, Clock, Globe, Mail, MapPin, MessageCircle, Phone, ShieldCheck, Store } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { BUSINESS_STATUS, type Business } from "@/components/business/types";
import { ReportButton, ShareButton } from "@/components/listing-detail/Actions";
import { ListingGrid } from "@/components/listings/ListingCard";
import { Breadcrumbs } from "@/components/search/Breadcrumbs";
import { Badge, Container, EmptyState } from "@/components/ui";
import { SITE_URL } from "@/lib/config";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import type { ListingCard } from "@/types/api";

type Props = { params: Promise<{ slug: string }> };
type Place = { id: number; name: string };
type SeoMeta = { json_ld: Record<string, unknown> };

const getBusiness = cache(async (slug: string) => serverFetch<Business>(`/businesses/${encodeURIComponent(slug)}/`, { revalidate: 120 }).catch(() => null));

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const b = await getBusiness(slug);
  if (!b) return { title: "Business not found", robots: { index: false } };
  const description = (b.description || `${b.name} - ${b.business_type_display} on ESOKONI.`).replace(/\s+/g, " ").slice(0, 180);
  return {
    title: `${b.name} - ${b.business_type_display}`,
    description,
    alternates: { canonical: routes.business(b.slug) },
    robots: b.verified ? undefined : { index: false, follow: true },
    openGraph: { title: b.name, description, url: routes.business(b.slug), images: b.logo || b.banner ? [{ url: (b.banner || b.logo) as string }] : undefined },
  };
}

function social(url: string, base: string) {
  if (!url) return "";
  return url.startsWith("http") ? url : `${base}${url.replace(/^@/, "")}`;
}

export default async function Storefront({ params }: Props) {
  const { slug } = await params;
  const b = await getBusiness(slug);
  if (!b) notFound();
  const [items, districts, seo] = await Promise.all([
    serverFetch<ListingCard[]>(`/businesses/${b.slug}/listings/`, { revalidate: 120 }).catch(() => [] as ListingCard[]),
    serverFetch<Place[]>("/locations/districts/", { revalidate: 3600 }).catch(() => [] as Place[]),
    b.verified ? serverFetch<SeoMeta>(`/seo/meta/?path=${encodeURIComponent(`/businesses/${b.slug}`)}`, { revalidate: 600 }).catch(() => null) : null,
  ]);
  const district = districts.find((d) => d.id === b.district)?.name;
  const url = `${SITE_URL}${routes.business(b.slug)}`;
  const links = [
    b.website && { href: social(b.website, "https://"), label: "Website", icon: Globe },
    b.facebook && { href: social(b.facebook, "https://facebook.com/"), label: "Facebook" },
    b.instagram && { href: social(b.instagram, "https://instagram.com/"), label: "Instagram" },
    b.tiktok && { href: social(b.tiktok, "https://tiktok.com/@"), label: "TikTok" },
  ].filter(Boolean) as { href: string; label: string; icon?: typeof Globe }[];

  return (
    <>
      {seo?.json_ld && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(seo.json_ld) }} />}
      <div className="relative h-36 bg-navy-800 sm:h-52">
        {b.banner && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={b.banner} alt="" className="size-full object-cover" />
        )}
      </div>
      <Container className="pb-28 md:pb-12">
        <div className="-mt-12 flex flex-wrap items-end gap-4 sm:-mt-16">
          {b.logo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={b.logo} alt={`${b.name} logo`} className="size-24 rounded-card border-4 border-white bg-white object-cover shadow-card sm:size-32" />
          ) : (
            <span className="grid size-24 place-items-center rounded-card border-4 border-white bg-navy-700 text-white shadow-card sm:size-32">
              <Store className="size-10" aria-hidden="true" />
            </span>
          )}
          <div className="min-w-0 flex-1 pb-1">
            <h1 className="flex flex-wrap items-center gap-2 text-2xl font-extrabold text-navy-800 sm:text-3xl">
              {b.name}
              {b.verified && <BadgeCheck className="size-6 text-emerald-700" aria-label="Verified business" />}
            </h1>
            <p className="text-muted">{b.business_type_display}{district ? ` · ${district}` : ""}</p>
          </div>
          <ShareButton url={url} title={b.name} text={`${b.name} on ESOKONI`} />
        </div>

        <div className="mt-4">
          <Breadcrumbs items={[{ name: "Home", href: "/" }, { name: "Businesses", href: "/businesses" }, { name: b.name }]} />
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0 space-y-6">
            {b.description && (
              <section>
                <h2 className="text-lg font-bold text-navy-800">About</h2>
                <p className="mt-2 whitespace-pre-line leading-relaxed text-ink">{b.description}</p>
              </section>
            )}
            {b.active_categories.length > 0 && (
              <ul className="flex flex-wrap gap-2">
                {b.active_categories.map((c) => (
                  <li key={c.id}>
                    <Link href={routes.category(c.slug)} className="rounded-full border border-line bg-white px-3 py-1.5 text-sm font-semibold text-navy-800 hover:bg-navy-50">{c.name}</Link>
                  </li>
                ))}
              </ul>
            )}
            <section>
              <h2 className="mb-4 text-lg font-bold text-navy-800">Adverts ({items.length})</h2>
              {items.length ? <ListingGrid items={items} /> : <EmptyState title="No live adverts right now" text="Check back soon, or contact the business." />}
            </section>
          </div>

          <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
            <div className="space-y-3 rounded-card border border-line bg-white p-5 shadow-card">
              {b.verified ? (
                <p className="flex gap-2 text-sm text-emerald-800">
                  <ShieldCheck className="size-5 shrink-0" aria-hidden="true" /> {b.verification_note}
                </p>
              ) : (
                <Badge tone={BUSINESS_STATUS[b.status]?.tone ?? "neutral"} icon={<Clock className="size-3" />}>{BUSINESS_STATUS[b.status]?.label ?? b.status}</Badge>
              )}
              {b.phone && (
                <a href={`tel:${b.phone}`} className="flex h-11 items-center justify-center gap-2 rounded-control bg-navy-800 font-semibold text-white hover:bg-navy-700">
                  <Phone className="size-4" aria-hidden="true" /> {b.phone}
                </a>
              )}
              {b.whatsapp_url && (
                <a href={b.whatsapp_url} target="_blank" rel="noopener noreferrer" className="flex h-11 items-center justify-center gap-2 rounded-control bg-emerald-700 font-semibold text-white hover:bg-emerald-800">
                  <MessageCircle className="size-4" aria-hidden="true" /> WhatsApp
                </a>
              )}
              {b.email && (
                <a href={`mailto:${b.email}`} className="flex h-11 items-center justify-center gap-2 rounded-control border border-navy-200 font-semibold text-navy-800 hover:bg-navy-50">
                  <Mail className="size-4" aria-hidden="true" /> E-mail
                </a>
              )}
              {(b.physical_address || district) && (
                <p className="flex gap-2 text-sm text-ink">
                  <MapPin className="size-4 shrink-0 text-muted" aria-hidden="true" /> {[b.physical_address, district].filter(Boolean).join(", ")}
                </p>
              )}
              {links.length > 0 && (
                <ul className="flex flex-wrap gap-x-4 gap-y-1 border-t border-line pt-3 text-sm">
                  {links.map((l) => (
                    <li key={l.label}>
                      <a href={l.href} target="_blank" rel="noopener noreferrer nofollow" className="font-semibold text-emerald-700 hover:underline">{l.label}</a>
                    </li>
                  ))}
                </ul>
              )}
              <p className="text-xs text-muted">On ESOKONI since {new Date(b.created_at).toLocaleDateString("en-UG", { month: "long", year: "numeric" })}</p>
            </div>
            <ReportButton reference={String(b.id)} targetType="business" label="Report this business" />
          </aside>
        </div>
      </Container>
    </>
  );
}
