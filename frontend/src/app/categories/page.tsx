import type { Metadata } from "next";
import Link from "next/link";

import { CategoryIcon } from "@/components/icons/CategoryIcon";
import { Breadcrumbs } from "@/components/search/Breadcrumbs";
import { Container, EmptyState } from "@/components/ui";
import { getCategoryTree } from "@/lib/categories";
import { routes } from "@/lib/routes";

export const metadata: Metadata = {
  title: "All categories",
  description: "Property, vehicles, electronics, agriculture and livestock, services and more - every category on ESOKONI.",
  alternates: { canonical: "/categories" },
};

export default async function CategoriesPage() {
  const tree = await getCategoryTree();
  return (
    <Container className="py-6">
      <Breadcrumbs items={[{ name: "Home", href: "/" }, { name: "All categories" }]} />
      <h1 className="mt-2 text-2xl font-extrabold text-navy-800 sm:text-3xl">All categories</h1>
      {tree.length === 0 ? (
        <div className="mt-6">
          <EmptyState title="Categories could not be loaded" text="Please refresh the page in a moment." />
        </div>
      ) : (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tree.map((c) => (
            <section key={c.id} className="rounded-card border border-line bg-white p-5 shadow-card">
              <Link href={routes.category(c.slug)} className="group flex items-center gap-3">
                <span className="grid size-11 place-items-center rounded-full bg-emerald-50 text-emerald-700">
                  <CategoryIcon name={c.icon} className="size-5" />
                </span>
                <span>
                  <span className="block font-bold text-navy-800 group-hover:underline">{c.name}</span>
                  <span className="text-xs text-muted">{c.count.toLocaleString("en-UG")} adverts</span>
                </span>
              </Link>
              {c.children.length > 0 && (
                <ul className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-sm">
                  {c.children.map((k) => (
                    <li key={k.id}>
                      <Link href={routes.category(k.slug)} className="text-muted hover:text-emerald-700">
                        {k.name} <span className="text-xs">({k.count})</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>
      )}
    </Container>
  );
}
