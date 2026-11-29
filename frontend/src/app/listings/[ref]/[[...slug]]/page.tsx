import type { Metadata } from "next";
import { notFound, permanentRedirect } from "next/navigation";
import { cache } from "react";

import { ReportButton, SaveButton, ShareButton, ViewTracker } from "@/components/listing-detail/Actions";
import { ContactPanel } from "@/components/listing-detail/ContactPanel";
import { Gallery } from "@/components/listing-detail/Gallery";
import { MobileContact } from "@/components/listing-detail/MobileContact";
import { OrderBox } from "@/components/orders/OrderBox";
import { Description, SellerCard, Specifications, Summary } from "@/components/listing-detail/Summary";
import { Videos } from "@/components/listing-detail/Videos";
import { ListingCard as Card, ListingGrid } from "@/components/listings/ListingCard";
import { Breadcrumbs, type Crumb } from "@/components/search/Breadcrumbs";
import { Container } from "@/components/ui";
import { findCategory, getCategoryTree } from "@/lib/categories";
import { SITE_URL } from "@/lib/config";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import type { ListingCard, ListingDetail } from "@/types/api";
import { formatMoney, slugify } from "@/utils/format";

type Props = { params: Promise<{ ref: string; slug?: string[] }> };
type SeoMeta = { title: string; description: string; image: string; json_ld: Record<string, unknown> };

// One Django call per request, shared by generateMetadata and the page.
const getListing = cache(async (ref: string) =>
  serverFetch<ListingDetail>(`/listings/${encodeURIComponent(ref.toUpperCase())}/`, { revalidate: 60 }).catch(() => null),
);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { ref } = await params;
  const l = await getListing(ref);
  if (!l) return { title: "Advert not found", robots: { index: false } };
  const where = l.location ? ` in ${l.location}` : "";
  const description = (l.description || "").replace(/\s+/g, " ").slice(0, 180);
  const url = routes.listing(l.public_reference, l.title);
  const image = l.photos[0]?.image || l.photo || undefined;
  return {
    title: `${l.title} - ${l.price_label || formatMoney(l.price, l.currency)}${where}`,
    description,
    alternates: { canonical: url },
    openGraph: { title: l.title, description, url, type: "website", images: image ? [{ url: image }] : undefined },
    twitter: { card: image ? "summary_large_image" : "summary" },
  };
}

export default async function ListingPage({ params }: Props) {
  const { ref, slug } = await params;
  const l = await getListing(ref);
  if (!l) notFound();

  // Old, short or edited links go to the one canonical address.
  const want = slugify(l.title);
  if (ref !== l.public_reference || (slug ?? []).join("/") !== want) permanentRedirect(routes.listing(l.public_reference, l.title));

  const [tree, related, sellerItems, seo] = await Promise.all([
    getCategoryTree().catch(() => []),
    serverFetch<ListingCard[]>(`/listings/${l.public_reference}/related/`, { revalidate: 300 }).catch(() => []),
    serverFetch<ListingCard[]>(`/sellers/${l.seller.public_id}/listings/`, { revalidate: 300 }).catch(() => []),
    serverFetch<SeoMeta>(`/seo/meta/?path=${encodeURIComponent(`/listings/${l.public_reference}`)}`, { revalidate: 300 }).catch(() => null),
  ]);
  const more = sellerItems.filter((x) => x.public_reference !== l.public_reference).slice(0, 6);
  const similar = related.filter((x) => x.public_reference !== l.public_reference).slice(0, 8);

  const hit = findCategory(tree, l.category.slug);
  const crumbs: Crumb[] = [
    { name: "Home", href: "/" },
    ...(hit ? hit.path.map((c) => ({ name: c.name, href: routes.category(c.slug) })) : [{ name: l.category.name, href: routes.category(l.category.slug) }]),
    { name: l.title },
  ];
  const url = `${SITE_URL}${routes.listing(l.public_reference, l.title)}`;
  const order = l.ordering ? (
    <OrderBox reference={l.public_reference} title={l.title} price={l.price} currency={l.currency} sellerId={l.seller.id} ordering={l.ordering} />
  ) : null;
  const shareText = `${l.title} - ${l.price_label || formatMoney(l.price, l.currency)} on ESOKONI`;

  return (
    <>
      {seo?.json_ld && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({ ...seo.json_ld, url }) }} />}
      <ViewTracker reference={l.public_reference} />
      <Container className="pb-36 pt-4 md:pb-10">
        <Breadcrumbs items={crumbs} />

        <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="min-w-0 space-y-6">
            <Gallery photos={l.photos} title={l.title} />
            <div className="lg:hidden">
              <Summary listing={l} />
            </div>
            {order && <div className="lg:hidden">{order}</div>}
            <Specifications listing={l} />
            <Description listing={l} />
            {l.videos.length > 0 && <Videos videos={l.videos} title={l.title} />}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
              <ReportButton reference={l.public_reference} />
              {l.expires_at && (
                <p className="text-xs text-muted">Advert runs until {new Date(l.expires_at).toLocaleDateString("en-UG", { day: "numeric", month: "short", year: "numeric" })}</p>
              )}
            </div>
            {/* Beside the tall contact column on computers, so the page has no empty gap. */}
            {more.length > 0 && (
              <section aria-labelledby="more-h">
                <h2 id="more-h" className="mb-4 text-xl font-bold text-navy-800">More from this seller</h2>
                <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-3">
                  {more.map((item) => (
                    <Card key={item.public_reference} item={item} />
                  ))}
                </div>
              </section>
            )}
          </div>

          <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
            <div className="hidden rounded-card border border-line bg-white p-5 shadow-card lg:block">
              <Summary listing={l} />
            </div>
            {order && <div className="hidden lg:block">{order}</div>}
            <div className="flex items-center justify-between gap-2">
              <SaveButton reference={l.public_reference} />
              <ShareButton url={url} title={l.title} text={shareText} reference={l.public_reference} />
            </div>
            <div className="hidden md:block">
              <ContactPanel reference={l.public_reference} title={l.title} sellerId={l.seller.id} />
            </div>
            <SellerCard listing={l} />
          </aside>
        </div>

        {similar.length > 0 && (
          <section className="mt-10" aria-labelledby="similar-h">
            <h2 id="similar-h" className="mb-4 text-xl font-bold text-navy-800">Similar adverts</h2>
            <ListingGrid items={similar} />
          </section>
        )}
      </Container>

      {/* Phones: price always in view; "Contact seller" opens the form as a slide-up card. */}
      <MobileContact
        reference={l.public_reference}
        title={l.title}
        sellerId={l.seller.id}
        price={l.price === null ? l.price_label : formatMoney(l.price, l.currency)}
      />
    </>
  );
}
