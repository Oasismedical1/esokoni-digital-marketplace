import type { Metadata } from "next";

import { Container } from "@/components/ui";
import { ResultsView } from "@/components/search/ResultsView";
import { Breadcrumbs } from "@/components/search/Breadcrumbs";
import { serverFetch } from "@/lib/server-api";
import { cleanParams, toQueryString, type RawParams } from "@/lib/search-params";
import type { SearchResponse } from "@/types/api";

type Props = { searchParams: Promise<RawParams> };

export async function generateMetadata({ searchParams }: Props): Promise<Metadata> {
  const q = cleanParams(await searchParams).q;
  return {
    title: q ? `${q} - search results` : "Search adverts",
    robots: { index: false, follow: true }, // search results are not indexed; category pages are
  };
}

export default async function SearchPage({ searchParams }: Props) {
  const params = cleanParams(await searchParams);
  const data = await serverFetch<SearchResponse>(`/marketplace/search/${toQueryString(params)}`, { revalidate: 30 }).catch(() => null);
  const q = params.q ?? "";
  return (
    <Container className="py-6">
      <Breadcrumbs items={[{ name: "Home", href: "/" }, { name: q ? `Search: ${q}` : "All adverts" }]} />
      <h1 className="mt-2 text-2xl font-extrabold text-navy-800 sm:text-3xl">{q ? `Results for “${q}”` : "All adverts"}</h1>
      <div className="mt-5">
        <ResultsView data={data} params={params} basePath="/search" searchName={q || "All adverts"} />
      </div>
    </Container>
  );
}
