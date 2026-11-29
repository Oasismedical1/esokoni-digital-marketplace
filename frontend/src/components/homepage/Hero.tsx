import { Plus } from "lucide-react";
import Link from "next/link";

import { SearchBoxSlot } from "@/components/navigation/SearchBox";
import { buttonClasses } from "@/components/ui";
import { routes } from "@/lib/routes";
import type { Banner, CategoryNode } from "@/types/api";

import { BannerSlider } from "./BannerSlider";

export function Hero({ categories, examples, banners }: { categories: CategoryNode[]; examples: string[]; banners: Banner[] }) {
  const cats = categories.map((c) => ({ slug: c.slug, name: c.name }));
  return (
    <section className="relative overflow-hidden bg-navy-800 text-white">
      <div aria-hidden="true" className="pointer-events-none absolute -right-24 -top-24 size-96 rounded-full bg-emerald-500/20 blur-3xl" />
      <div aria-hidden="true" className="pointer-events-none absolute -bottom-32 left-1/3 size-96 rounded-full bg-gold-500/15 blur-3xl" />
      <div className={`relative mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 sm:py-14 lg:items-center lg:px-8 ${banners.length ? "lg:grid-cols-[1.4fr_1fr]" : ""}`}>
        <div>
          <h1 className="text-3xl font-extrabold leading-tight sm:text-5xl">
            Discover. <span className="text-emerald-300">Advertise.</span> <span className="text-gold-300">Connect.</span>
          </h1>
          <p className="mt-3 max-w-2xl text-base text-navy-100 sm:text-lg">
            Your marketplace for finding products, property, vehicles, services and business opportunities.
          </p>
          <div className="mt-6 max-w-5xl rounded-card bg-white/10 p-2 ring-1 ring-white/15 backdrop-blur">
            <SearchBoxSlot size="lg" categories={cats} showPlace />
          </div>
          {examples.length > 0 && (
            <p className="mt-3 flex flex-wrap items-center gap-2 text-sm text-navy-100">
              <span>Try:</span>
              {examples.slice(0, 4).map((ex) => (
                <Link key={ex} href={routes.search({ q: ex })} className="rounded-full bg-white/10 px-3 py-1 hover:bg-white/20">
                  {ex}
                </Link>
              ))}
            </p>
          )}
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={routes.postAd} className={buttonClasses("gold", "lg")}>
              <Plus className="size-5" aria-hidden="true" />
              Post an advert
            </Link>
            <Link
              href="/categories"
              className="inline-flex h-12 items-center justify-center rounded-control border border-white/40 px-6 text-base font-semibold text-white transition-colors hover:border-white/70 hover:bg-white/10"
            >
              Browse categories
            </Link>
          </div>
        </div>
        {banners.length > 0 && (
          <div className="hidden lg:block">
            <BannerSlider banners={banners} />
          </div>
        )}
      </div>
    </section>
  );
}
