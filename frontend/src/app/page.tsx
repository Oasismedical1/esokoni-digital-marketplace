import type { Metadata } from "next";
import Link from "next/link";

import { BannerSlider } from "@/components/homepage/BannerSlider";
import { BusinessStrip } from "@/components/homepage/BusinessStrip";
import { CategoryGrid } from "@/components/homepage/CategoryGrid";
import { ForYou } from "@/components/homepage/ForYou";
import { Hero } from "@/components/homepage/Hero";
import { AppPromo, HowItWorks, WhyEsokoni } from "@/components/homepage/Promises";
import { Section } from "@/components/homepage/Section";
import { ListingGrid } from "@/components/listings/ListingCard";
import { Alert, Container, EmptyState, buttonClasses } from "@/components/ui";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import type { HomeData } from "@/types/api";

export const metadata: Metadata = {
  title: { absolute: "ESOKONI - Buy and sell in Uganda: land, cars, phones, livestock and more" },
  alternates: { canonical: "/" },
};

const EMPTY: HomeData = {
  search_placeholder: "", search_examples: [], categories: [], featured: [], recent: [], popular: [],
  businesses_near_you: [], recommended: [], recently_viewed: [], banners: { hero: [], middle: [], notice: [] },
};

/** ESOKONI homepage (Stage 9.2). The same for every visitor and refreshed every minute; personal picks load in the browser. */
export default async function HomePage() {
  let data = EMPTY;
  let offline = false;
  try {
    data = await serverFetch<HomeData>("/marketplace/home/", { revalidate: 60 });
  } catch {
    offline = true;
  }
  const websiteLd = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "ESOKONI",
    url: process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000",
    potentialAction: { "@type": "SearchAction", target: "/search?q={search_term_string}", "query-input": "required name=search_term_string" },
  };

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(websiteLd) }} />
      <Hero categories={data.categories} examples={data.search_examples} banners={data.banners.hero} />
      <Container className="pb-6">
        {offline && (
          <Alert tone="warning" title="Adverts could not be loaded" className="mt-6">
            Please refresh the page in a moment.
          </Alert>
        )}

        {data.categories.length > 0 && (
          <Section title="Popular categories" href="/categories" linkLabel="All categories">
            <CategoryGrid categories={data.categories} />
          </Section>
        )}

        {data.featured.length > 0 && (
          <Section title="Featured adverts" subtitle="Promoted by sellers across Uganda" href={routes.search({ featured: "1" })}>
            <ListingGrid items={data.featured} />
          </Section>
        )}

        <Section title="Recently added" href={routes.search({ ordering: "newest" })}>
          {data.recent.length ? (
            <ListingGrid items={data.recent.slice(0, 8)} />
          ) : (
            <EmptyState
              title="Be the first to advertise"
              text="Post your advert free of charge and reach buyers across Uganda."
              action={<Link href={routes.postAd} className={buttonClasses("primary", "md")}>Post an advert</Link>}
            />
          )}
        </Section>

        <ForYou />

        {data.banners.middle.length > 0 && (
          <div className="mt-10 sm:mt-14">
            <BannerSlider banners={data.banners.middle} wide />
          </div>
        )}

        {data.popular.length > 0 && (
          <Section title="Trending this month" subtitle="The adverts buyers are looking at most" href={routes.search({ ordering: "popular" })}>
            <ListingGrid items={data.popular} />
          </Section>
        )}

        {data.businesses_near_you.length > 0 && (
          <Section title="Featured businesses" subtitle="Verified shops, dealers and agents" href="/businesses">
            <BusinessStrip businesses={data.businesses_near_you} />
          </Section>
        )}

        <Section title="Why choose ESOKONI?">
          <WhyEsokoni />
        </Section>

        <Section title="How ESOKONI works">
          <HowItWorks />
        </Section>

        <div className="mt-10 sm:mt-14">
          <AppPromo />
        </div>
      </Container>
    </>
  );
}
