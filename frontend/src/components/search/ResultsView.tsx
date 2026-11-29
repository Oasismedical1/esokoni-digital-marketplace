import Image from "next/image";
import Link from "next/link";
import { Suspense } from "react";

import { ListingGrid } from "@/components/listings/ListingCard";
import { EmptyState, buttonClasses } from "@/components/ui";
import { routes } from "@/lib/routes";
import type { DetailFilter, SearchResponse } from "@/types/api";

import { FiltersPanel } from "./FiltersPanel";
import { Pagination } from "./Pagination";
import { ResultsBar } from "./ResultsBar";

const ORDERINGS = ["relevant", "newest", "oldest", "price_asc", "price_desc", "popular"];

/** Filters on the left (a drawer on phones), results on the right. Used by search and category pages. */
export function ResultsView({ data, params, basePath, details = [], searchName }: {
  data: SearchResponse | null;
  params: Record<string, string>;
  basePath: string;
  details?: DetailFilter[];
  searchName: string;
}) {
  const page = Math.max(1, Number(params.page) || 1);
  const { page: _p, ...linkParams } = params;
  return (
    <div className="grid gap-6 lg:grid-cols-[17rem_1fr]">
      <aside className="hidden lg:block">
        <div className="sticky top-20 max-h-[calc(100dvh-6rem)] overflow-y-auto rounded-card border border-line bg-white px-4 py-3 shadow-card">
          <Suspense>
            <FiltersPanel details={details} />
          </Suspense>
        </div>
      </aside>
      <div className="min-w-0 space-y-4">
        <Suspense>
          <ResultsBar count={data?.count ?? 0} details={details} orderings={ORDERINGS} searchName={searchName} />
        </Suspense>
        {data?.sponsor && (
          <Link
            href={routes.business(data.sponsor.business.slug)}
            className="flex items-center gap-3 rounded-card border border-gold-300 bg-gold-50 p-3 hover:bg-gold-100"
          >
            {data.sponsor.business.logo && (
              <span className="relative size-12 overflow-hidden rounded-control bg-white">
                <Image src={data.sponsor.business.logo} alt="" fill sizes="48px" className="object-cover" />
              </span>
            )}
            <span className="text-sm">
              <span className="block text-xs font-semibold uppercase tracking-wider text-gold-800">Sponsored · {data.sponsor.category}</span>
              <span className="font-bold text-navy-800">{data.sponsor.business.name}</span>
            </span>
          </Link>
        )}
        {data === null ? (
          <EmptyState title="Adverts could not be loaded" text="Please refresh the page in a moment." />
        ) : data.results.length === 0 ? (
          <EmptyState
            title="No adverts match"
            text="Try fewer filters, another district or different words. You can also save this search and we will tell you when a matching advert is posted."
            action={<Link href={routes.postAd} className={buttonClasses("primary", "md")}>Post an advert</Link>}
          />
        ) : (
          <>
            <ListingGrid items={data.results} className="md:grid-cols-3 lg:grid-cols-3 xl:grid-cols-4" />
            <Pagination basePath={basePath} params={linkParams} page={page} count={data.count} />
          </>
        )}
      </div>
    </div>
  );
}
