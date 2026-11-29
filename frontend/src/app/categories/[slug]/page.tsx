import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { CategoryIcon } from "@/components/icons/CategoryIcon";
import { Breadcrumbs } from "@/components/search/Breadcrumbs";
import { ResultsView } from "@/components/search/ResultsView";
import { Container } from "@/components/ui";
import { findCategory, getCategoryTree } from "@/lib/categories";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import { cleanParams, toQueryString, type RawParams } from "@/lib/search-params";
import type { CategoryFilters, SearchResponse } from "@/types/api";

type Props = { params: Promise<{ slug: string }>; searchParams: Promise<RawParams> };

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const { slug } = await params;
  const hit = findCategory(await getCategoryTree(), slug);
  if (!hit) return { title: "Category not found", robots: { index: false } };
  const filtered = Object.keys(cleanParams(await searchParams)).length > 0;
  const name = hit.node.name;
  return {
    title: `${name} for sale and rent in Uganda`,
    description: `Browse ${hit.node.count.toLocaleString("en-UG")} ${name.toLowerCase()} adverts on ESOKONI. Compare prices across districts and contact sellers directly.`,
    alternates: { canonical: routes.category(slug) },
    robots: filtered ? { index: false, follow: true } : undefined, // filtered copies point search engines to the main page
    openGraph: { title: `${name} | ESOKONI`, url: routes.category(slug) },
  };
}

export default async function CategoryPage({ params, searchParams }: Props) {
  const { slug } = await params;
  const tree = await getCategoryTree();
  const hit = findCategory(tree, slug);
  if (!hit) notFound();
  const query = cleanParams(await searchParams, { category: slug });
  const [data, filters] = await Promise.all([
    serverFetch<SearchResponse>(`/marketplace/search/${toQueryString(query)}`, { revalidate: 30 }).catch(() => null),
    serverFetch<CategoryFilters>(`/marketplace/categories/${slug}/filters/`, { revalidate: 300 }).catch(() => null),
  ]);
  const { node, path } = hit;
  const { category: _c, ...urlParams } = query;
  return (
    <Container className="py-6">
      <Breadcrumbs
        items={[
          { name: "Home", href: "/" },
          { name: "Categories", href: "/categories" },
          ...path.map((c) => ({ name: c.name, href: routes.category(c.slug) })),
        ]}
      />
      <div className="mt-3 flex items-center gap-3">
        <span className="grid size-12 place-items-center rounded-full bg-emerald-50 text-emerald-700">
          <CategoryIcon name={node.icon} className="size-6" />
        </span>
        <div>
          <h1 className="text-2xl font-extrabold text-navy-800 sm:text-3xl">{node.name}</h1>
          <p className="text-sm text-muted">{node.count.toLocaleString("en-UG")} live adverts</p>
        </div>
      </div>
      {node.children.length > 0 && (
        <div className="-mx-4 mt-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0">
          {node.children.map((c) => (
            <Link key={c.id} href={routes.category(c.slug)} className="shrink-0 rounded-full border border-line bg-white px-4 py-2 text-sm font-medium hover:border-emerald-300 hover:bg-emerald-50">
              {c.name} <span className="text-muted">({c.count})</span>
            </Link>
          ))}
        </div>
      )}
      <div className="mt-5">
        <ResultsView data={data} params={urlParams} basePath={routes.category(slug)} details={filters?.details ?? []} searchName={node.name} />
      </div>
    </Container>
  );
}
